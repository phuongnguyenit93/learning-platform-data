# Transaction Boundaries in an API Request

When a REST API receives `POST /api/v1/orders`, saving the order may also require reserving inventory, creating line items, and recording status history. If one step fails after earlier steps have already been durably persisted, the system can end up with an order that has no reserved stock or deducted inventory without an order. A **transaction boundary** defines which changes must succeed together and when they take effect.

In the **INTEGRATION_API_REST** module, learners design APIs starting from resources, URIs, methods, HTTP status codes, and data contracts. In the **Business Consistency** chapter, a sound API contract must also answer: **when the client receives a response, how far has the business state been committed, which invariants are protected, and what happens if the request fails or is retried?** This lesson focuses on transactions **within the scope of a single API request** using Java/Spring and a relational database, while also clarifying the limits when coordinating with other systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the HTTP request lifecycle from the database transaction lifecycle and determine when commit or rollback occurs.
2. Choose a `@Transactional` boundary at the application service layer to protect a **business invariant**.
3. Explain why checking and then updating in two separate steps easily causes race conditions; apply atomic updates, locks, or optimistic locking where appropriate.
4. Distinguish a single-database transaction from HTTP calls, message brokers, emails, or external payment providers; understand when a transactional outbox or multi-step workflow is needed.
5. Design HTTP status codes, idempotency, and rollback tests, as well as handle cases where data has committed but the client never received the response.

## 2. An HTTP Request Is Not Automatically a Transaction

HTTP is a request/response exchange protocol. A database transaction is a unit of work processed by a database management system according to ACID properties: **atomicity**, **consistency**, **isolation**, and **durability**. These two scopes are related, but they are **not identical**:

- A request may be rejected during authentication, validation, or authorization **before** any transaction begins.
- A read request may execute one or more queries; it does not necessarily open a long-lived write transaction for the entire request.
- A service-layer transaction may finish and **commit before** the controller builds or serializes the HTTP response.
- A request may call multiple services, each using a different transaction. There is no guarantee that the entire request is atomic unless explicitly designed that way.
- A request may enqueue an asynchronous job and return `202 Accepted` while the business operation is not yet complete.
- A client losing its connection or hitting a timeout **does not prove** the database rolled back; the server may have already committed successfully.

### 2.1. Common Scope in Spring MVC

~~~mermaid
sequenceDiagram
    participant C as Client
    participant H as Controller
    participant S as Transactional service
    participant D as Database
    C->>H: POST /api/v1/orders
    Note over H: Authenticate, validate HTTP contract
    H->>S: placeOrder(command)
    Note over S,D: Transaction manager starts transaction
    S->>D: Conditional UPDATE on inventory
    D-->>S: Number of updated rows
    S->>D: INSERT purchase_order
    Note over S,D: Flush and COMMIT
    D-->>S: Commit succeeded
    S-->>H: OrderReceipt
    H-->>C: 201 Created + Location
~~~

`@Transactional` is placed on a service method invoked **through a Spring proxy**. The proxy opens the transaction before running the business logic and commits after the method completes normally. If the commit fails, the proxy throws an exception instead of returning a success result to the controller. The controller should only send `201 Created` once the service has returned normally and the transaction has committed.

The example above illustrates the common sequence, but **whether the HTTP response reaches the client is an independent event**. The response can be lost on the network after commit, body serialization can fail after commit, or a gateway can time out while the server is still processing. Therefore, you must not infer that "because the client did not receive `201`, the database did not write."

### 2.2. Distinguishing ACID Properties from Business Consistency

| Concept | Meaning in an Order-Creation Operation | Limitation to Remember |
| --- | --- | --- |
| Atomicity | Inventory reservation and order creation commit together or roll back together | Covers only resources participating in the **same transaction** |
| Consistency | Every committed state satisfies constraints and invariants | The database does not automatically know all business rules; constraints and logic must be designed |
| Isolation | Concurrent requests do not produce invalid outcomes by interfering with one another | Depends on isolation level, query patterns, locks, and constraints |
| Durability | Once committed, data remains persisted per the database's guarantees | Does not mean an email was sent or a partner API responded |

A transaction boundary should follow **one cohesive business action**: for example, "reserve stock and create a pending order," "transfer funds between two accounts in the same database," or "confirm a goods receipt and increment stock." Do not choose boundaries simply by line count, repository count, or the entire HTTP lifecycle.

## 3. Identify Invariants Before Writing Annotations

Suppose the order-placement domain specifies:

1. The requested quantity must be positive and the SKU must exist within an authorized sales scope.
2. `inventory.available` must be non-negative.
3. If an order in `PENDING` status has been created, the corresponding quantity has been reserved; if no order is created, no quantity is reserved.
4. Each `clientReference` for a customer identifies at most one order; this constraint helps reduce duplicates, though it is not a complete idempotency mechanism.
5. One tenant's order must never affect another tenant's inventory.

We can represent the related data as follows:

| Table | Typical Columns | Required Constraints |
| --- | --- | --- |
| `inventory` | `tenant_id`, `sku_id`, `available` | Unique key on tenant/SKU; `CHECK (available >= 0)` if supported by the DB |
| `purchase_order` | `id`, `tenant_id`, `customer_id`, `client_reference`, `status` | PK; `UNIQUE (tenant_id, customer_id, client_reference)`; relevant FKs |
| `order_item` | `order_id`, `sku_id`, `quantity` | FK, `CHECK (quantity > 0)` |
| `outbox_event` (if needed) | `id`, `aggregate_id`, `event_type`, `payload`, `created_at` | Persist event in the same transaction as the order |

Not every system must use this exact table layout. What matters is identifying **which states must never exist after commit** and adding constraints enforceable by the database. Constraints are the last line of defense against concurrent requests, batch jobs, or other code paths.

### 3.1. Choosing Start and End Points

A well-scoped order-creation transaction typically looks like this:

~~~text
HTTP: validate JSON, authenticate user, check rate limits
      |
      v
application service: BEGIN TRANSACTION
    - verify permissions and tenant scope for the data involved
    - reserve inventory quantity via an atomic operation
    - create the order and line items
    - (optional) write an outbox event
application service: COMMIT
      |
      v
HTTP: 201 Created, Location: /api/v1/orders/{id}
~~~

Do not hold a database transaction open while uploading large files, waiting for user input, calling a slow service over HTTP, sending email, or waiting for a message broker acknowledgment. Long-running transactions hold connections and locks, increase deadlock risk, and reduce throughput. This rule should be balanced with business requirements rather than treating a single fixed transaction duration as universally optimal.

## 4. Java/Spring Example: Placing an Order and Reserving Inventory in the Same Transaction

Assume Spring Boot 3, Spring Data JPA, and a relational database. The entity, repository, and `CurrentTenant` types below are illustrative application components, not a complete project. A real application needs corresponding entity mappings, SQL migrations, validation, and authentication.

### 4.1. HTTP Controller Only Delegates to the Service

~~~java
public record PlaceOrderRequest(
    @NotNull UUID skuId,
    @Min(1) int quantity,
    @NotBlank String clientReference
) {}

public record OrderReceipt(UUID id, String status) {}

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderApplicationService orders;

    public OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<OrderReceipt> create(
            @Valid @RequestBody PlaceOrderRequest request,
            Authentication authentication) {
        // Customer identity has been verified by the authentication mechanism.
        OrderReceipt result =
            orders.placeOrder(authentication.getName(), request);

        URI location = URI.create("/api/v1/orders/" + result.id());
        return ResponseEntity.created(location).body(result);
    }
}
~~~

The controller handles binding/validation and builds the HTTP response. `authentication.getName()` is the principal authenticated by Spring Security; never take a self-asserted `customerId` or `tenantId` from the client to escalate privileges. The service must also verify that the caller is authorized to purchase within the tenant and that the SKU is sellable within that scope; authorization must not be assumed solely from having a principal.

### 4.2. Service Protecting Atomicity

~~~java
@Service
public class OrderApplicationService {
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final CurrentTenant currentTenant;

    public OrderApplicationService(
            InventoryRepository inventory,
            OrderRepository orders,
            CurrentTenant currentTenant) {
        this.inventory = inventory;
        this.orders = orders;
        this.currentTenant = currentTenant;
    }

    @Transactional
    public OrderReceipt placeOrder(
            String customerId, PlaceOrderRequest request) {
        String tenantId = currentTenant.requiredTenantId();
        // Business policy verifies customer permissions within the tenant.

        int updated = inventory.reserveIfEnough(
            tenantId, request.skuId(), request.quantity());
        if (updated != 1) {
            throw new InsufficientInventoryException();
        }

        PurchaseOrder order = PurchaseOrder.pending(
            tenantId,
            customerId,
            request.skuId(),
            request.quantity(),
            request.clientReference());
        orders.save(order);

        return new OrderReceipt(order.getId(), "PENDING");
    }
}

public class InsufficientInventoryException extends RuntimeException {
    public InsufficientInventoryException() {
        super("Insufficient inventory to reserve the requested quantity");
    }
}
~~~

Because the service method is invoked through a Spring bean, `@Transactional` wraps both the `inventory` update and the `purchase_order` insert. If the insert fails due to a constraint, or an exception triggers a rollback, the stock reservation in the same database transaction is also rolled back. Every repository in the example must participate in **the same transaction manager / same database**. Writing to two independent databases does not make a standard `@Transactional` atomic across both.

Notice the order of operations: in the demo, insufficient stock is detected **before** inserting the order, yet rollback is still essential for failures occurring after stock has been deducted (such as an order insert violating a unique key). In more complex workflows, the order, line items, point-in-time pricing, and outbox event may all need to be persisted in the same transaction.

### 4.3. Updating Inventory with a Single Conditional SQL Statement

One way to avoid race conditions is to perform the check and decrement inside **one** `UPDATE` statement:

~~~java
public interface InventoryRepository
        extends JpaRepository<Inventory, InventoryId> {

    @Modifying
    @Query(value = """
        UPDATE inventory
           SET available = available - :quantity
         WHERE tenant_id = :tenantId
           AND sku_id = :skuId
           AND available >= :quantity
        """, nativeQuery = true)
    int reserveIfEnough(
        @Param("tenantId") String tenantId,
        @Param("skuId") UUID skuId,
        @Param("quantity") int quantity);
}
~~~

If `quantity > 0`, the item is authorized for sale, and each SKU within a tenant has exactly one row, then `updated == 1` indicates a successful reservation. `updated == 0` can mean the SKU does not exist, does not belong to the tenant, or has insufficient stock; define error responses carefully so cross-tenant resource existence is not leaked. The database locks/contends on the row during the update, and `available >= :quantity` is evaluated as part of the atomic write according to database semantics. In PostgreSQL under `READ COMMITTED`, concurrent `UPDATE`s on the same row serialize updates and re-evaluate the condition against the appropriate row version; verify exact behavior on your target DB and isolation level.

Do not read `available` into Java, check `available >= requested`, and then call `save(entity)` without concurrency control. Two requests could both observe `available=1` and both decide to accept the order. With native or bulk updates in JPA, the persistence context may hold a stale cached `Inventory` entity; do not reuse cached entity state after a bulk update without clearing or refreshing appropriately. You can also add a `CHECK (available >= 0)` constraint so the database rejects invalid data.

### 4.4. HTTP Errors Mapped Outside the Transaction

~~~java
@RestControllerAdvice
public class OrderErrorHandler {

    @ExceptionHandler(InsufficientInventoryException.class)
    public ProblemDetail insufficientInventory(
            InsufficientInventoryException exception) {
        ProblemDetail detail =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        detail.setTitle("Cannot create order with current inventory state");
        detail.setDetail("Insufficient inventory to place the order.");
        return detail;
    }
}
~~~

If the API uses Problem Details (RFC 9457), the exchange may look like:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{"skuId":"11111111-1111-4111-8111-111111111111",
 "quantity":2,
 "clientReference":"checkout-abc-001"}

HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Cannot create order with current inventory state",
  "status": 409,
  "detail": "Insufficient inventory to place the order."
}
~~~

This is an illustrative request/response pair. `409 Conflict` fits when an operation conflicts with the **current state** of a resource; if the system uses a different status code for insufficient stock, define it consistently in OpenAPI and the error contract. `@ControllerAdvice` must map the error after the transaction has rolled back; never swallow the error and return `201` as if the transaction succeeded.

## 5. Concurrency Issues When Multiple Requests Update Together

Getting the transaction boundary right is **not enough** to protect every invariant under concurrency. Isolation level, read/update patterns, and constraints determine the outcome. Consider inventory with only one unit left:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant D as Database
    participant B as Request B
    A->>D: SELECT available = 1
    B->>D: SELECT available = 1
    A->>D: Decide to reserve 1
    B->>D: Decide to reserve 1
    Note over A,B: If checked only in Java, both may accept the order
~~~

Using `UPDATE ... WHERE available >= :quantity` prevents both requests from reserving the single remaining unit. Other techniques include:

| Technique | Appropriate When | Things to Watch Out For |
| --- | --- | --- |
| Atomic conditional `UPDATE` | Incrementing/decrementing counters, reserving stock, conditional state transitions | Check affected row count; include tenant and version/state predicates |
| Optimistic locking (`@Version`) | Read-heavy workloads, low contention, avoiding long-held locks | Detect version mismatch; roll back and either retry with bounds or return conflict |
| Pessimistic row lock (`SELECT ... FOR UPDATE`) | Must read and then decide based on current state | Keep transactions short; lock in a consistent order, handle deadlocks/timeouts |
| Unique constraint / FK / check | Invariant can be expressed directly in the database | Always needed alongside concurrent code paths; map constraint violations appropriately |
| Higher isolation (`SERIALIZABLE`) | Multi-row read/write conditions prone to subtle anomalies | May require retrying aborted transactions; lowers concurrency, cost varies by DB |

### 5.1. Optimistic Concurrency via Version

Example of updating `PUT /api/v1/orders/{id}` using an ETag:

~~~http
GET /api/v1/orders/42 HTTP/1.1
Authorization: Bearer <token>

HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"42","status":"PENDING"}
~~~

The client updates based on the exact version it read:

~~~http
PATCH /api/v1/orders/42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-v7"
Content-Type: application/json

{"status":"CANCELLED"}
~~~

The server must compare `If-Match` against the resource's actual version and perform a conditional update **inside the transaction**, not merely compare in memory before writing. If the precondition fails, return `412 Precondition Failed`; if the endpoint requires `If-Match`, return `428 Precondition Required` when it is missing. JPA `@Version` helps detect updates based on a stale version, but mapping the HTTP ETag to the JPA version must be explicitly designed and verified during the write. When HTTP preconditions are not used, business concurrency conflicts are typically mapped to `409 Conflict`.

### 5.2. Protecting Multiple Records and Multiple Invariants

When transferring funds from account A to account B in the same database, check the balance and write both updates within **one transaction**. However, two concurrent transfers still require locking or conditional updates to prevent overdrafts. When locking multiple rows, choose a consistent lock order to reduce deadlocks. For invariants like "at most one active booking per seat," a **conditional unique constraint** or proper locking mechanism is usually far safer than `SELECT COUNT(*)` followed by `INSERT`.

Do not arbitrarily raise every transaction to `SERIALIZABLE`. First identify the anomaly to prevent, measure contention, apply appropriate predicates/constraints/locking, and only raise isolation where needed. Spring's `Isolation.DEFAULT` follows the database default: PostgreSQL defaults to `READ COMMITTED`, while MySQL InnoDB defaults to `REPEATABLE READ`; do not assume all databases behave identically.

## 6. Common Misconceptions About `@Transactional`

### 6.1. Proxies, Self-Invocation, and Where to Place Transactions

In Spring with proxy-based transaction management, calls to `@Transactional` methods must pass **through the Spring proxy**. Risky example:

~~~java
@Service
class UnsafeOrderService {
    public void process() {
        saveOrder(); // Internal call on `this` may bypass the proxy.
    }

    @Transactional
    public void saveOrder() {
        // Writes to multiple tables without the expected transaction.
    }
}
~~~

The solution is to place the boundary on an application service method called by a controller or another Spring-managed bean, or split the service into separate beans as appropriate. Avoid placing `@Transactional` on private methods or classes instantiated with `new`, where the proxy cannot intercept calls. With Spring AOP, pay special attention to self-invocation, `final` methods, and bean instantiation. AspectJ weaving or reactive stacks have different execution mechanics.

As a rule, place transactions at the **application service** layer, which represents a use case such as `placeOrder()` or `transferFunds()`. Mechanically placing `@Transactional` on every repository or controller tends to fragment transactions, stretch them across HTTP handling, or accidentally couple boundaries to low-level details.

### 6.2. Checked Exceptions, Catching Errors, and Rollback

Under Spring's default behavior, unchecked exceptions (`RuntimeException`) and `Error` trigger rollback; checked exceptions do not by default. If business logic uses a checked exception to represent a failure that must roll back, configure it explicitly:

~~~java
@Transactional(rollbackFor = BusinessRuleException.class)
public OrderReceipt execute(PlaceOrderRequest request)
        throws BusinessRuleException {
    // Writes data and may throw BusinessRuleException.
}
~~~

This is illustrative; `BusinessRuleException` is an application-defined checked exception. If code catches an exception **inside** a transactional method, only logs it, and returns normally, the transaction may commit whatever writes already occurred. Only catch exceptions when you know how to recover safely, or rethrow them; if you must handle the error inside the transaction, mark the transaction rollback-only via the appropriate transaction API. Distinguish domain errors (such as insufficient stock) from infrastructure errors (deadlocks, connection drops); do not turn every database error into HTTP 409.

### 6.3. Flush, Commit, and Data Visibility Timing

Calling JPA `save()` does not guarantee SQL has already been sent; `flush()` pushes changes from the persistence context to the database, **but does not mean commit**. Constraints may fail at flush or at commit, depending on constraint type and database engine. The transaction commits after the transactional method returns through the proxy; if commit fails, the controller must not treat the method as having succeeded.

`@Transactional(readOnly = true)` is primarily an optimization hint/setting applied by the framework and driver where supported; do not treat it as an authorization policy or a guarantee that every database will block writes. `timeout` on `@Transactional` bounds execution time according to transaction manager/driver capabilities; it does not automatically abort blocking network calls or replace HTTP/gateway timeouts.

### 6.4. Propagation and Independent Transactions

| Propagation | Typical Behavior | Risk If Misunderstood |
| --- | --- | --- |
| `REQUIRED` (default) | Joins the existing transaction or starts a new one | A service called from elsewhere may be pulled into a larger outer transaction |
| `REQUIRES_NEW` | Suspends the current transaction and opens an independent one | The inner transaction may commit even if the outer transaction rolls back |
| `MANDATORY` | Requires an existing transaction | Calling outside a transaction fails; useful to enforce use-case boundaries |
| `NOT_SUPPORTED` | Executes outside any current transaction | Does not provide atomicity for writes inside |
| `NESTED` | May use savepoints when supported by the transaction manager | Not a true "independent transaction," and not uniformly supported across DBs/JPA |

For example, an audit-logging helper using `REQUIRES_NEW` can commit a "succeeded" log entry even if the outer order transaction rolls back. Only use an independent transaction when separate state is intentional and consistency is designed accordingly. Nested transactions also consume connections and locks; consider pool sizing and deadlock risk.

### 6.5. Async Tasks and Thread Context

Imperative transactions are normally bound to the current thread. `@Async` methods, `CompletableFuture` tasks on another thread, or post-response callbacks **do not automatically inherit** an open transaction. With Reactor/WebFlux, use the corresponding reactive transaction mechanisms rather than assuming `ThreadLocal` works like Spring MVC. Data needing post-request processing should be committed as a durable state/job/outbox record, and then executed by a worker in its own transaction with proper idempotency and authorization.

## 7. Do Not Combine HTTP Calls and Message Brokers into One Database Transaction

Charging a payment provider, sending a confirmation email, or publishing to Kafka/RabbitMQ does not become atomic simply because a Java method has `@Transactional`. Consider this flawed example:

~~~java
@Transactional
public void createAndNotify(PlaceOrderRequest request) {
    orderRepository.save(/* ... */);
    paymentClient.charge(/* ... */); // Calls an external service.
    emailClient.send(/* ... */);     // Non-rollbackable side effect.
}
~~~

Suppose the email sends successfully and then the database rolls back: the email has already gone out. Or the database holds locks while a provider is slow; if the client disconnects and retries, the customer could be charged twice. A local database `@Transactional` cannot unsend an email or automatically reverse a provider's charge. When coordinating across multiple services, design an explicit business workflow with intermediate states, idempotency, and compensating actions where needed.

### 7.1. Transactional Outbox for Post-Commit Notifications

A common way to avoid "order created but no event emitted" is to write an outbox record **in the same transaction** as the domain change:

~~~mermaid
flowchart LR
    A["POST /orders"] --> B["DB transaction"]
    B --> C["UPDATE inventory"]
    B --> D["INSERT purchase_order"]
    B --> E["INSERT outbox_event"]
    C --> F["COMMIT together"]
    D --> F
    E --> F
    F --> G["Outbox worker"]
    G --> H["Broker / other service"]
    H --> I["Idempotent consumer processing"]
~~~

At commit time, **both the order and the outbox event exist together**. A worker outside the request transaction reads pending events, publishes them to the broker, and marks them delivered. The worker may crash after the broker accepts the message but before marking it sent, causing a redelivery; therefore, consumers must deduplicate by event ID or business key. An outbox prevents losing notifications across the DB-to-broker boundary, **but does not guarantee system-wide exactly-once effects** without consumer idempotency.

`@TransactionalEventListener(phase = AFTER_COMMIT)` can suit post-commit work where occasional loss is acceptable, but **does not replace a durable outbox** when event delivery is mandatory: the process can crash between commit and callback execution.

For payments or multi-system workflows, the request transaction often records only `PENDING`/`ACCEPTED` and the intent to process; a worker or saga later transitions it to `CONFIRMED` or `FAILED`. Return `202 Accepted` when the API has only **accepted the work for processing**, along with a job/status resource or `Location` header if available. Do not return `201 Created` claiming a business step is complete when it actually still depends on an external provider.

## 8. When the Client Retries: Committed, Yet Response Lost

The most critical scenario for write APIs:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST /orders + Idempotency-Key: abc
    A->>D: BEGIN, write order
    D-->>A: COMMIT succeeded
    A--xC: 201 lost due to network error
    C->>A: Retry POST /orders + same key
    Note over A,D: Look up previously committed result
    A-->>C: Return corresponding result, do not create a second order
~~~

To let clients retry safely, an API can use an **Idempotency-Key** for operations such as order creation or payment. When designing it, define:

1. Key scope: e.g., `tenantId + customerId + HTTP method + route + Idempotency-Key`; never use a global client-supplied key without namespacing.
2. Bind the key to a **request fingerprint** (payload, action); reusing the same key with a different payload must be rejected per contract rather than silently overwriting the result.
3. Persist the result/resource identifier and processing state atomically with the business mutation. An idempotency record row with a unique constraint handles concurrent requests contending on the same key per policy.
4. If the initial request has not finished yet, define the response for duplicate in-flight requests: e.g., `409 Conflict`, `202 Accepted`, or a contract-specific retry state; **never** let both execute the business logic concurrently.
5. Define a retention/TTL policy and security controls; do not delete records sooner than the window in which clients may retry.

Example:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: "order-req-7e9d"
Content-Type: application/json

{"skuId":"11111111-1111-4111-8111-111111111111",
 "quantity":1,
 "clientReference":"checkout-abc-001"}

HTTP/1.1 201 Created
Location: /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f
Content-Type: application/json

{"id":"8c9b4ca4-2211-4cd0-a949-d176bcb8e35f","status":"PENDING"}
~~~

`Idempotency-Key` is an optional contract enforced by the API; do not assume `POST` requests are inherently idempotent. `PUT` has idempotent semantics under HTTP, yet the backend must still implement concurrency handling, external side effects, and lost-response handling properly. The `clientReference` unique constraint in the earlier example detects duplicates, **but does not automatically replay the same response or reject a reused key with a different payload**. Full idempotency requires its own protocol.

### 8.1. A Timeout Does Not Reveal the Commit Outcome

If a client or gateway times out at 5 seconds, the transaction may have committed at second 4 with the response arriving late, or it may still be holding locks and roll back afterward. Never automatically retry an operation with side effects **using a new key**. The client should read status via a stable identifier or retry with the same `Idempotency-Key` within the supported window. For transient transaction errors such as deadlocks or serialization failures, the server may retry **the entire transaction from the start** with bounded attempts and backoff—only when operations inside have no uncontrolled external side effects.

## 9. HTTP Contracts Reflecting Transaction State

| Case | Typical Status | Relationship to Transaction |
| --- | --- | --- |
| Invalid input schema/type/validation | `400 Bad Request` (or `422 Unprocessable Content` per contract) | Rejected before writing; no write transaction needed |
| Unauthenticated / unauthorized | `401 Unauthorized` / `403 Forbidden` | Checked early and in the business layer; no side effects |
| Resource does not exist / outside visible scope | `404 Not Found` per policy | Disallows operating on resources of another tenant |
| Insufficient stock or conflicting state | `409 Conflict` | Transaction rolls back; current state disallows operation |
| `If-Match` no longer matches | `412 Precondition Failed` | No write performed when not based on expected version |
| Required `If-Match` missing | `428 Precondition Required` | Write not started when precondition is missing |
| Order created and committed | `201 Created` + `Location` | Resource durably persisted in the DB |
| Updated successfully with no body | `204 No Content` | Change committed |
| Job accepted, processing not complete | `202 Accepted` | Intent/job persisted; final effect arrives later |
| DB/broker temporarily unavailable | `503 Service Unavailable` if appropriate | Commit outcome may require verification after timeout |

Status codes are **contractual declarations**, not automatic proof of commit. A `5xx` error does not guarantee a rollback either: the server might commit and then fail while building the response. For `201`, return a `Location` pointing to an accessible resource or representative status; the URI need not be absolute if the contract permits relative URIs. For asynchronous order creation, avoid promising "completed" when only a job has been recorded.

Do not let an exception handler turn every `DataIntegrityViolationException` into `409` without classifying the constraint; a foreign-key violation from corrupt server data, a unique violation from idempotency, and a connection error have different meanings. Internal logs must hold enough detail for investigation, while responses must never expose SQL, stack traces, connection strings, or other tenants.

## 10. Testing Transaction Boundaries and Concurrency

Proper testing should prove **invariants hold after failure**, not merely verify HTTP status codes. For transactions, verify whether data actually committed or rolled back from an **independent** observing transaction.

### 10.1. Core Test Matrix

| Scenario | Expected Status | Post-Request Database Verification |
| --- | --- | --- |
| Valid order creation, stock available | `201` | Order exists and inventory decreased exactly once |
| Insufficient stock | `409` | No order created; inventory unchanged |
| Order insert violates unique key after reserving stock | Error mapped per contract | Neither inventory deduction nor second order committed |
| Two concurrent requests for a SKU with 1 unit left | One succeeds, one fails appropriately | Inventory is non-negative; only one valid order exists |
| Two requests with same `Idempotency-Key` | Corresponding response per policy | One business action, one inventory deduction |
| Same key with different payload | Rejected per contract | No second order or stock reservation |
| Client disconnects after commit and retries | Replay / read status | No second order created |
| Tenant A customer requests Tenant B SKU | `404`/`403` per policy | No Tenant B rows modified |
| Publication worker crashes after sending event | Redelivery may occur | Consumer processes idempotently; no duplicated side effect |

### 10.2. Testing Real Rollbacks with Spring Boot

Illustrating an integration test against a database seeded with proper constraints, without wrapping the test method itself in a transaction:

~~~java
@SpringBootTest
class OrderTransactionIT {
    @Autowired OrderApplicationService service;
    @Autowired InventoryRepository inventory;
    @Autowired OrderRepository orders;

    @Test
    void duplicateReferenceRollsBackInventoryReservation() {
        // Fixture already has order (tenant-a, alice, ref-01);
        // SKU currently has 5 available units.
        UUID skuId = UUID.fromString(
            "11111111-1111-4111-8111-111111111111");
        int before = inventory.available("tenant-a", skuId);
        long orderCountBefore = orders.count();

        assertThrows(DataIntegrityViolationException.class, () ->
            service.placeOrder("alice",
                new PlaceOrderRequest(skuId, 1, "ref-01")));

        assertThat(inventory.available("tenant-a", skuId))
            .isEqualTo(before);
        assertThat(orders.count()).isEqualTo(orderCountBefore);
    }
}
~~~

This skeleton assumes an `inventory.available(tenantId, skuId)` helper and fixtures created via migrations or test setup. In context, the test's `CurrentTenant` must resolve `tenant-a`, and `purchase_order` must have an actual unique constraint on `(tenant_id, customer_id, client_reference)`. Standard JUnit, AssertJ, and Spring imports are required. Depending on the JPA provider and flush timing, the exception may occur at commit; the test must inspect the database **after the proxied method completes**.

Do not simply put `@Transactional` on a test method and rely on end-of-test rollback: it can make a test pass because **the test itself rolled back**, hiding a broken transaction boundary in production code. For rollback and concurrency tests, run against a PostgreSQL/MySQL version matching production (e.g., via Testcontainers), seed data independently, manage cleanup carefully, and observe results from a separate transaction.

### 10.3. Testing Concurrent Requests

With 1 unit of a SKU left, launch **two parallel requests** with different customers/references for the same SKU. Synchronize their start (using a barrier/latch) so both invoke the service through the real Spring bean, then assert that exactly one request creates an order and inventory becomes 0 while the other is rejected per policy. Repeat enough times to expose contention bugs, without treating stress-test runs as mathematical proof; stronger guarantees come from **atomic SQL, isolation behavior, and database constraints**.

When testing ETag/optimistic locking, have two clients read version `v7` and both submit updates. One update must succeed, the other must receive `412` or `409` depending on the contract, and no lost update may occur. When testing an outbox, simulate a worker crash right after publishing to verify consumer deduplication—not only the happy path.

## 11. Hands-on Exercises

**Exercise 1 — Draw the boundary.** An API `POST /api/v1/transfers` must debit account A, credit account B (in the same database), and send an email. Diagram the sequence from HTTP controller through the transaction, identify which operations must share one transaction, which should be emitted after commit, and what happens if the email succeeds while the database rolls back.

**Exercise 2 — Fix the race condition.** Two requests simultaneously order a SKU with 1 unit remaining. Current code:

~~~java
Inventory item = inventory.findById(skuId).orElseThrow();
if (item.getAvailable() > 0) {
    item.setAvailable(item.getAvailable() - 1);
    inventory.save(item);
    orders.save(PurchaseOrder.pending(...));
}
~~~

Fix this using an atomic conditional `UPDATE` or optimistic locking and wrap all writes in a `@Transactional` application service. Write a concurrency test proving neither negative inventory nor two orders claiming the single unit can occur.

**Exercise 3 — Rollback and exceptions.** A service catches `BusinessRuleException` (checked) after updating inventory and still returns `OrderReceipt`. Analyze when the transaction commits erroneously, fix it with `rollbackFor` or an appropriate exception policy, and add a test proving inventory remains unchanged on failure.

**Exercise 4 — Lost response.** The server commits an order, then the gateway times out before the client receives `201`. The client retries `POST`. Design the `Idempotency-Key` contract: key scope, unique constraint, request fingerprint, in-flight handling, result replay, and TTL. Given two concurrent requests with the same key, explain why only one order is created.

**Exercise 5 — Separate external side effects.** A service saves an order, then calls an HTTP payment provider and publishes a message inside the same `@Transactional`. Refactor it to atomic state/outbox persistence, a worker running outside the request transaction, an idempotent consumer, and `PENDING`/`CONFIRMED`/`FAILED` status handling. Define when to return `201`, when to return `202`, and which endpoint clients use to poll progress.

### Evaluation Criteria

A solution meets requirements when it: (1) starts and ends the database transaction in the application service; (2) protects invariants via justified atomic writes or locking/constraints; (3) rolls back all related changes if a post-write step fails; (4) does not assume external side effects roll back automatically; (5) distinguishes created/accepted/conflict/precondition in the HTTP contract; and (6) tests concurrent requests, duplicate requests, post-commit lost responses, and cross-tenant isolation with assertions on final database state.

## 12. Checklist When Reviewing Write APIs

- [ ] One business action has a clear service-layer transaction boundary; controllers do not hold transactions open while sending responses or waiting on external I/O.
- [ ] Tables/records requiring atomicity share one datasource/transaction manager; database constraints enforce invariants.
- [ ] Concurrent contention is handled via atomic conditional updates, `@Version`, row locks, or appropriate isolation—not `SELECT` then `save`.
- [ ] Exceptions, rollback rules, propagation, and self-invocation have been reviewed; errors are not swallowed to produce partial commits.
- [ ] Tenant, user permissions, and object ownership come from authenticated sources; every update is scoped accordingly.
- [ ] `save`, `flush`, and `commit` are distinguished; commit failures are never turned into success responses.
- [ ] HTTP clients, brokers, email, and payment providers are kept out of local DB transactions; outbox/workflows are used where needed.
- [ ] Write APIs have an idempotency strategy and retry handling for post-commit client timeouts.
- [ ] HTTP statuses and Problem Details match resource state, sync/async semantics, and concurrency conflicts.
- [ ] Integration tests inspect the database from an independent transaction, covering rollback after partial writes, concurrency, and post-error state.

**Core takeaway:** A transaction boundary should encompass **the changes within a single database that must jointly satisfy a business invariant**. An HTTP request is only the transport surface: data commits before results reach the client, external systems do not automatically roll back with a local transaction, and retried requests must be governed by an explicit idempotency contract and concurrency controls.
