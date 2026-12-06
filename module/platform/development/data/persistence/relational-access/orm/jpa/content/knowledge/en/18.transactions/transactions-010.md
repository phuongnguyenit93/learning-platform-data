# Avoiding External System Calls While Holding a Database Transaction

In Java applications using JPA, a database transaction usually wraps operations such as creating an order, updating inventory, recording payments, or changing business status. A transaction allows changes belonging to the **same database transaction** to commit or roll back consistently. However, it does not automatically ensure that operations outside the database—such as calling HTTP APIs, sending emails, publishing messages, or requesting a payment gateway—will succeed or roll back alongside the transaction.

A common design mistake is writing:

```java
@Transactional
public void placeOrder(CheckoutRequest request) {
    Order order = createOrderInDatabase(request);
    paymentGateway.charge(request.paymentToken(), order.getTotal());
    emailService.sendConfirmation(order);
}
```

If `paymentGateway.charge(...)` waits on the network for several seconds, the database transaction can remain open throughout that entire duration. If the email is sent yet the transaction ultimately rolls back, the recipient receives a notification for a nonexistent order. If the network times out after the payment provider **already charged the card**, the application cannot know the outcome for sure from the exception alone.

**Core principle:** Keep database transactions **short and focused on database changes needing atomicity**. Never place external service calls or work with uncontrolled latency inside a transaction holding locks, snapshots, connections, or JPA state unless there is an exceptionally strong reason and mechanism.

This lesson belongs to the **Transactions** chapter in the *Data Persistence Relational Access ORM JPA* module, explaining the reasons, consequences, alternative designs, and implementations using JPA/Spring, transactional outbox, idempotent processing, and sagas.

## 1. Defining Boundaries: What Does a Database Transaction Protect?

A database transaction can group changes such as:

```sql
BEGIN;

INSERT INTO purchase_order (...);
UPDATE inventory SET available = available - 1 WHERE ...;
INSERT INTO payment_record (...);

COMMIT;
```

If the transaction rolls back, data changes within that transaction are undone per DB rules. In JPA, `EntityManager` and the persistence context coordinate entity operations, while the transaction manager decides commit/rollback.

However, the following statement is not a database SQL operation:

```java
paymentGateway.charge(cardToken, amount);
```

It may send an HTTP request to an external system. That system owns its own database/transaction and **does not automatically participate in the application's JPA database transaction**.

Boundary diagram:

```text
                  Java Application
                        |
           +------------+------------+
           |                         |
           v                         v
    JPA EntityManager          Payment Gateway API
           |                         |
           v                         v
    Application's DB           Provider's Database
           |                         |
      BEGIN / COMMIT             Separate transaction
       or ROLLBACK              + separate network result

      Local DB rollback  -X->  Does not auto-cancel external charge
```

Common external calls outside the database:

- HTTP/gRPC calls to payment gateways, shipping services, tax lookups, or CRM systems.
- Sending emails, SMS, or push notifications.
- Publishing messages to Kafka, RabbitMQ, SQS, or similar platforms.
- Uploading files to object storage or transferring content over FTP/SFTP.
- Calling webhooks to partners.
- Interacting with another database not participating in a properly coordinated transaction mechanism.
- Executing heavy work like PDF rendering, large report computation, or document signing via an external service.

The common issue is not that "using the network is always wrong"; the issue is **latency, failure modes, and atomicity not sharing the same boundary as the current database transaction**.

## 2. Why Is Calling External Systems While Holding a Transaction Risky?

### 2.1. Uncontrolled Transaction Duration

An internal SQL statement may complete in milliseconds, whereas an HTTP request to another system can:

- Finish fast if the network is healthy.
- Slow down due to DNS, TLS handshakes, proxies, queues, or overloaded upstreams.
- Time out after several seconds.
- Be retried per client policy.
- Hang indefinitely if timeouts are misconfigured.
- Succeed on the partner's side yet lose the response.

When the call sits **inside** a `@Transactional` method, the transaction can stay open until the method exits and the transaction interceptor commits or rolls back.

```text
Avoid:

  BEGIN ---- UPDATE inventory ---- HTTP call (4 seconds) ---- COMMIT
  |                                                             |
  +---------------- transaction remains open -------------------+

Aim for:

  BEGIN ---- UPDATE inventory / INSERT outbox ---- COMMIT
  |                                                  |
  +---------- short transaction ---------------------+

                                                       HTTP call
                                                       outside transaction
```

### 2.2. Locks Can Be Held Much Longer

If a prior statement in the transaction updated an inventory row:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 42;
```

the database may hold related locks until commit/rollback. If code then waits on the payment gateway, other transactions wanting to update the same row may have to wait.

Consequences:

- Increased lock wait times.
- Increased risk of deadlocks or lock timeouts.
- Reduced throughput on "hot" rows such as flash-sale inventory.
- Increased latency for requests that do not even call the payment gateway.
- Potential cascading amplification when many transactions block each other.

Lock types, lock durations, and isolation details depend on the database and SQL statements, so do not claim **every read transaction locks every row**. Still, holding transactions open long after DML increases contention risk.

### 2.3. Connection Pool Pressure

An active transaction involves transaction resources and may hold a JDBC connection for much of its lifetime. Acquisition/release mechanics depend on the provider and transaction manager; do not assume a transaction always holds one exact connection from start to finish. Even so, long-running transactions increase resource occupancy duration.

Illustrative example:

```text
Max connection pool: 20
Per request:
  DB SQL work:    30 ms
  Partner HTTP:   3,000 ms

If holding connection almost the entire time:
  ~3,030 ms / request

If DB transaction is shortened:
  ~30 ms DB / request
  HTTP runs outside the transaction
```

These numbers are only an example to illustrate impact, not a benchmark. Actual results depend on measuring your project's pool, isolation, and connection handling.

### 2.4. Prolonged Snapshots, Undo/Redo, and DB Resources

Even without holding row locks like an update, a long transaction can:

- Hold transaction snapshots per isolation rules.
- Increase MVCC row-version pressure or cleanup backlog.
- Extend retention of transaction logs and resources.
- Widen the conflict window at commit time.
- Trigger "long-running transaction" alerts in monitoring.

Exact impacts depend on PostgreSQL, MySQL/InnoDB, Oracle, SQL Server, or other DBs. Never apply one DBMS's row-locking description as a universal rule for all DBs.

### 2.5. External Systems Do Not Roll Back with the Database

```java
@Transactional
public void registerUser(RegisterRequest request) {
    User user = userRepository.save(new User(request.email()));

    emailClient.sendWelcomeMessage(request.email());

    // This step might fail due to UNIQUE/FK/optimistic lock.
    auditRepository.save(new AuditRecord(...));
}
```

If the email was sent yet the transaction rolls back, the user receives a welcome message even though the user was never created. Conversely, if sending the email fails, should the DB transaction roll back? The answer is not decided merely by an HTTP exception; it is a business decision requiring deliberate design.

## 3. Counterexample: Checkout Calling Payment Gateway Inside `@Transactional`

Suppose an e-commerce app needs to:

1. Validate cart.
2. Create order.
3. Decrement or reserve stock.
4. Request payment.
5. Send confirmation.

Deceptively concise code:

```java
@Service
public class CheckoutService {

    private final OrderRepository orders;
    private final InventoryRepository inventory;
    private final PaymentGatewayClient paymentGateway;

    public CheckoutService(
            OrderRepository orders,
            InventoryRepository inventory,
            PaymentGatewayClient paymentGateway
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.paymentGateway = paymentGateway;
    }

    @Transactional
    public Long checkout(CheckoutRequest request) {
        Order order = Order.pending(request.customerId());
        orders.save(order);

        inventory.reserve(order.getItems());

        // Anti-pattern: HTTP call while DB transaction is open.
        PaymentResult result = paymentGateway.charge(
            request.paymentMethodToken(),
            order.getTotalAmount()
        );

        order.applyPaymentResult(result);
        return order.getId();
    }
}
```

Here `@Transactional` is `org.springframework.transaction.annotation.Transactional`. Repositories are Spring Data JPA examples and `PaymentGatewayClient` is an HTTP/gRPC abstraction; these are not standard JPA APIs.

### 3.1. Failure Scenarios

| Scenario | DB in Transaction | Payment Gateway | Risk |
|---|---|---|---|
| Gateway responds after 5s | Transaction waits long | May succeed | Lock/pool/latency spike |
| Gateway times out before processing | Transaction may roll back | Not charged | Can retry, yet status must be verified |
| Gateway charges yet response lost | App sees timeout | Already charged | Retry without idempotency double-charges |
| Gateway charges, DB commit fails | DB rolls back | Already charged | Money and order out of sync |
| Gateway returns declined | DB may roll back | Not charged | Decide whether to persist declined payment record |
| DB rolls back on optimistic lock | Data not committed | Charge may succeed | No automatic rollback from gateway |

**Especially important:** A timeout does not prove the request was not executed on the partner side. It only proves the application **did not receive a confirmation response within the timeout window**.

### 3.2. Transactions Do Not Make HTTP Atomic

A payment call inside `@Transactional` is not a two-phase commit. Spring/JPA manages the application's database transaction, while the gateway is an independent participant.

Even if the DB transaction manager uses JTA, a regular HTTP API does not automatically become an XA resource able to coordinate commit. Only when components are explicitly designed and configured for compatible distributed transactions does another coordination mechanism exist; this is neither default nor free of cost.

## 4. Separating Boundaries: Short Transactions, Work Outside Transactions

The simplest approach is splitting:

1. Transaction A: write initial state to the DB and commit.
2. Call external system **without holding Transaction A**.
3. Transaction B: write received outcome to the DB and commit.

```text
HTTP request
    |
    v
[Transaction A]
  - Create PENDING order
  - Reserve stock / write appropriate state
  - Commit
    |
    v
[Outside transaction]
  - Call payment gateway
  - Receive success / failure / timeout
    |
    v
[Transaction B]
  - Update order PAYMENT_SUCCEEDED
    or PAYMENT_FAILED / PAYMENT_UNKNOWN
  - Commit
```

This is the foundation of **state machines** and **sagas**. Yet splitting transactions **does not automatically create atomicity across A, the HTTP call, and B**: you need durable state, retry/compensation mechanisms, and idempotency.

### 4.1. Explicit Business States

Example:

```java
public enum OrderStatus {
    PENDING_PAYMENT,
    PAYMENT_PROCESSING,
    PAID,
    PAYMENT_FAILED,
    PAYMENT_UNKNOWN,
    CANCELLED
}
```

Do not just have a boolean `paid`, because timeouts create an **unknown outcome** state. The system must distinguish:

- Payment clearly declined.
- Payment clearly succeeded.
- No response, needs reconciliation.
- Order cancelled by business rules.
- A delayed callback or polling response from the gateway.

### 4.2. Three Service Layers: Spring Example

```java
@Service
public class CheckoutOrchestrator {

    private final OrderCommandService orderCommands;
    private final PaymentGatewayClient paymentGateway;

    public CheckoutOrchestrator(
            OrderCommandService orderCommands,
            PaymentGatewayClient paymentGateway
    ) {
        this.orderCommands = orderCommands;
        this.paymentGateway = paymentGateway;
    }

    // Do not open a DB transaction around the entire method.
    public Long checkout(CheckoutRequest request) {
        Long orderId =
            orderCommands.createPendingOrder(request);

        try {
            PaymentResult result = paymentGateway.charge(
                request.paymentToken(),
                request.idempotencyKey()
            );

            orderCommands.applyPaymentResult(orderId, result);
        } catch (PaymentTimeoutException ex) {
            orderCommands.markPaymentUnknown(orderId);
        }

        return orderId;
    }
}
```

And the DB-only service:

```java
@Service
public class OrderCommandService {

    private final OrderRepository orders;

    public OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Long createPendingOrder(CheckoutRequest request) {
        Order order = Order.pendingPayment(
            request.customerId(),
            request.items()
        );
        orders.save(order);
        return order.getId();
    }

    @Transactional
    public void applyPaymentResult(
            Long orderId,
            PaymentResult result
    ) {
        Order order = orders.findById(orderId)
            .orElseThrow();

        order.applyPaymentResult(result);
    }

    @Transactional
    public void markPaymentUnknown(Long orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow();

        order.markPaymentUnknown();
    }
}
```

`Order`, `CheckoutRequest`, `PaymentResult`, and `PaymentGatewayClient` are illustrative abstractions, not a full checkout program. Production code also needs idempotency, callback authentication, valid state transitions, reservation expiration, and reconciliation.

### 4.3. Why Split into Two Spring Beans?

In Spring's common proxy-based transaction model, calling another `@Transactional` method **within the same bean** may bypass the transaction interceptor (*self-invocation*). Separating the orchestrator and the transactional service makes transaction boundaries apply cleanly.

Do not merely move an HTTP call into a private method and think the transaction ended:

```java
@Transactional
public void checkout() {
    saveOrder();
    callExternalPayment(); // Still inside the transaction!
}
```

Transactions bind to execution boundaries and interceptors, not to a method named `callExternalPayment`.

### 4.4. A New Consequence: Failure Between Steps

If Transaction A commits yet the process dies **before calling the gateway**, the order can stay `PENDING` forever. If the gateway finishes charging yet the process dies **before Transaction B**, the order fails to reflect the outcome.

Hence the three-step pattern is only a basic skeleton. For high reliability, there must be a **durable source of pending work** so the system can recover after a crash—such as a transactional outbox.

## 5. Cases Where External Systems Can Be Called Before the Transaction

Not every HTTP call must run after a DB transaction. If an external step only fetches **reference data** prior to making a decision, it can run before opening the transaction:

```java
public QuoteResponse quoteAndCreate(
        QuoteRequest request
) {
    ExternalTaxQuote taxQuote =
        taxClient.calculateTaxes(request.items());

    return commandService.createWithQuote(
        request,
        taxQuote
    );
}
```

`commandService.createWithQuote` then opens the DB transaction to write data.

Benefits:

- Does not hold a DB transaction while waiting for the tax API response.
- Does not place network latency under transaction locks.
- Can apply dedicated timeouts, circuit breakers, and caches.

Yet understand the limits:

- Quote data may change between the API call and commit.
- Tax quotes may have expiration times or versions that must be saved per business rules.
- If the external call has a **side effect** (such as charging money), running it before the DB transaction is no longer a mere lookup, and a DB commit failure creates divergent state.
- A DB invariant checked before the transaction may be modified by another transaction; re-check or lock properly inside the transaction.

**Design tip:** Distinguish external calls that are **read-only and side-effect-free** from calls with **hard-to-reverse side effects**. They require different strategies.

## 6. Do Not Send Notifications Before Commit

An example:

```java
@Transactional
public void register(String email) {
    User user = new User(email);
    entityManager.persist(user);

    emailClient.sendWelcome(email); // Avoid this.
}
```

An email sent before commit can notify the user even if the database rolls back.

A bounded improvement is **after commit**:

```java
@Transactional
public void register(String email) {
    User user = new User(email);
    entityManager.persist(user);

    applicationEventPublisher.publishEvent(
        new UserCreatedEvent(user.getId(), email)
    );
}
```

Listener in Spring:

```java
@Component
public class WelcomeEmailListener {

    private final EmailClient emailClient;

    public WelcomeEmailListener(EmailClient emailClient) {
        this.emailClient = emailClient;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onUserCreated(UserCreatedEvent event) {
        emailClient.sendWelcome(event.email());
    }
}
```

This illustrates Spring's `@TransactionalEventListener`, not a standard JPA API. Once the transaction commits, the listener can start sending the email; the original DB transaction no longer waits on email during commit as it would when called mid-body before commit.

### 6.1. What Does AFTER_COMMIT Solve?

- Does not send email when the original transaction rolls back.
- Separates side effects from pre-commit DML.
- Clearer "committed" boundary than `@PostPersist`.

### 6.2. AFTER_COMMIT Is Not Yet Reliable Messaging

Risks remain:

- The process can crash **after commit yet before the callback runs**.
- The email server can fail when receiving the request.
- A synchronous listener can tie up the request thread long after commit even though the DB transaction ended.
- If the listener writes to the DB, it may need a **new transaction**; do not assume those writes commit safely inside the already finished transaction resources.
- If using `@Async`, jobs in the process's in-memory queue can still be lost if the process dies.

Therefore `AFTER_COMMIT` is better suited for **best-effort tasks or ones backed by separate retry systems**. For notifications, audits, or events that **must not be lost after DB commit**, use a transactional outbox.

### 6.3. JPA @PostPersist Is Not AFTER_COMMIT

```java
@PostPersist
void afterPersist() {
    // Only a lifecycle callback, does not guarantee commit.
}
```

`@PostPersist` can run prior to commit, depending on ID generation and INSERT/flush timing. Never use this callback as proof data committed, nor emit un-rollbackable external side effects from it.

## 7. Transactional Outbox: Writing Send Intent in the Same DB Transaction

This is one of the most important patterns when needing to:

- Commit business data.
- After commit, emit events or call external systems.
- Never lose the "intent to publish" if the process crashes between the two steps.
- Allow retries when the broker/HTTP gateway fails temporarily.

**Idea:** Within the **same database transaction**, write both the **business data** and an **outbox row** representing the work to send. Another process (relay/worker) reads committed outbox rows and performs the external work outside that transaction.

```text
            HTTP request
                 |
                 v
       +-----------------------+
       | Short DB transaction  |
       |-----------------------|
       | INSERT order          |
       | INSERT outbox_event   |
       | COMMIT                |
       +-----------------------+
                 |
                 v
       Database contains:
         Order PENDING
         Outbox event PENDING
                 |
                 | After commit
                 v
       Outbox relay / worker
                 |
                 | reads committed event
                 | closes DB tx
                 v
       Publish message / HTTP call
                 |
                 | ack / response
                 v
       New DB tx: mark PUBLISHED
                 |
                 v
       Consumer or target service
       handles idempotently
```

Here there is **no** code holding an order-update transaction while waiting for a broker ACK inside the same business transaction.

### 7.1. Illustrative Outbox Schema

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(40) NOT NULL,
    total_amount DECIMAL(14,2) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE outbox_event (
    event_id VARCHAR(36) PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    attempts INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL,
    available_at TIMESTAMP NOT NULL,
    claimed_until TIMESTAMP NULL,
    last_error VARCHAR(1000) NULL
);

CREATE INDEX ix_outbox_ready
ON outbox_event(status, available_at, created_at);
```

DDL is directional; `TEXT`, timestamps, indexes, and `SKIP LOCKED` depend on the DBMS. `event_id` uniquely identifies an event and serves as an **idempotency/deduplication key**.

The outbox stores **enough payload for the relay to perform the job**; do not merely store a reference to a managed JPA entity or proxy expecting a worker in another process to read the old context's object graph.

### 7.2. JPA Entity OutboxEvent

```java
package com.example.outbox;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Lob;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "outbox_event")
public class OutboxEvent {

    @Id
    @Column(name = "event_id", length = 36)
    private String eventId;

    @Column(name = "aggregate_type", nullable = false)
    private String aggregateType;

    @Column(name = "aggregate_id", nullable = false)
    private String aggregateId;

    @Column(name = "event_type", nullable = false)
    private String eventType;

    @Lob
    @Column(name = "payload_json", nullable = false)
    private String payloadJson;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "attempts", nullable = false)
    private int attempts;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "available_at", nullable = false)
    private Instant availableAt;

    @Column(name = "claimed_until")
    private Instant claimedUntil;

    @Column(name = "last_error", length = 1000)
    private String lastError;

    protected OutboxEvent() {
    }

    public static OutboxEvent pending(
            String aggregateType,
            String aggregateId,
            String eventType,
            String payloadJson
    ) {
        OutboxEvent event = new OutboxEvent();
        event.eventId = UUID.randomUUID().toString();
        event.aggregateType = aggregateType;
        event.aggregateId = aggregateId;
        event.eventType = eventType;
        event.payloadJson = payloadJson;
        event.status = "PENDING";
        event.attempts = 0;
        event.createdAt = Instant.now();
        event.availableAt = event.createdAt;
        return event;
    }
}
```

This example focuses on event creation. The relay needs methods to update claims, retries, statuses, and optimistic/concurrency checks; do not let the relay mutate fields directly without state-transition policies.

### 7.3. Writing Order and Outbox in the Same Transaction

```java
@Service
public class OrderCreationService {

    @PersistenceContext
    private EntityManager em;

    private final ObjectMapper objectMapper;

    public OrderCreationService(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Long createOrder(CreateOrderCommand command)
            throws JsonProcessingException {

        Order order = Order.pendingPayment(
            command.customerId(),
            command.items()
        );

        em.persist(order);

        // With IDENTITY or specific ID strategies, may need to
        // sync/prepare ID per mapping requirements.
        em.flush();

        PaymentRequestedPayload payload =
            new PaymentRequestedPayload(
                order.getId(),
                order.getTotalAmount(),
                command.paymentMethodTokenReference()
            );

        String payloadJson =
            objectMapper.writeValueAsString(payload);

        OutboxEvent outbox = OutboxEvent.pending(
            "Order",
            order.getId().toString(),
            "PaymentRequested",
            payloadJson
        );

        em.persist(outbox);

        return order.getId();
    }
}
```

`ObjectMapper`/`JsonProcessingException` belong to Jackson, `@Service`/`@Transactional` belong to Spring, and `Order`/`PaymentRequestedPayload` are illustrative domain types. If a method declares a checked exception, configure a matching **rollback policy** in Spring (e.g., `rollbackFor`), or move payload serialization to a validation step before opening the transaction. The example assumes valid serialization; production code should not leave checked exceptions outside the desired rollback policy.

Inside the transaction:

- If writing the order fails, the outbox does not commit.
- If writing the outbox fails, the order also does not commit.
- If both succeed, order and event commit together.
- The payment gateway **is not called** in this transaction.

Do not insert a broker or gateway call between `em.persist(order)` and `em.persist(outbox)`.

### 7.4. Source of Truth After Commit

After commit, the outbox row is **durable proof** that the system must proceed with sending the event.

If the API process crashes right after commit:

- The order row still exists.
- The outbox row still exists.
- An independently running relay can pick up and send the event.

If the transaction rolls back:

- Neither the order nor the outbox event is committed.
- The relay will not see rolled-back events.

This is the core benefit: **atomic DB write of the business record and the "intent to send."** It does not turn external message publishing itself into part of the DB commit.

## 8. Relay: Fetching DB Work Then Calling External Systems Without Holding a Transaction

A proper relay splits at least three steps:

1. **Claim** work in a short DB transaction.
2. **Publish/call HTTP** outside any DB transaction.
3. **Mark success/failure** in a new DB transaction.

```text
Transaction A: claim events
    BEGIN
    SELECT/UPDATE a batch of PENDING events
    status=CLAIMED, lease_until=...
    COMMIT

No DB transaction open:
    broker.publish(event) or httpClient.call(event)

Transaction B: update outcome
    BEGIN
    status=PUBLISHED or schedule retry
    COMMIT
```

A worker must not do:

```java
@Transactional
public void publishPending() {
    List<OutboxEvent> events = selectPendingAndLockRows();

    for (OutboxEvent event : events) {
        broker.publish(event); // Anti-pattern: sending while holding DB locks!
        event.markPublished();
    }
}
```

That code merely moves the problem from the web request into a background job, still holding transactions open while waiting on the broker and increasing lock contention.

### 8.1. Relay Algorithm Outline

```java
public void runBatch() {
    List<OutboxMessage> batch =
        outboxCommands.claimReadyBatch(50);
        // claimReadyBatch runs and commits a short DB transaction.

    for (OutboxMessage message : batch) {
        try {
            broker.publishAndWaitForAck(
                message.eventId(),
                message.eventType(),
                message.payloadJson()
            );

            outboxCommands.markPublished(
                message.eventId(),
                message.claimToken()
            );
            // New transaction, no network waiting inside.
        } catch (TransientBrokerException ex) {
            outboxCommands.scheduleRetry(
                message.eventId(),
                message.claimToken(),
                ex.getMessage()
            );
        }
    }
}
```

`OutboxMessage` is a DTO containing payload read from the DB. `claimToken` identifies the claim lease so an expired-lease worker cannot overwrite another worker's outcome; `outboxCommands` must have transactional methods actually applied by the framework.

As with all illustrative code, `broker.publishAndWaitForAck` requires a finite timeout. If publishing hangs, it still affects the worker thread, yet **must not hold DB transactions/locks while waiting**.

### 8.2. Claiming Safely with Multiple Workers

If two workers both read `PENDING` rows without atomic locking/claiming, both may emit the same event.

A database-specific option is locking ready rows with `SKIP LOCKED`, then updating leases in a short transaction. Conceptual PostgreSQL example:

```sql
BEGIN;

SELECT event_id
FROM outbox_event
WHERE
    (status = 'PENDING' AND available_at <= CURRENT_TIMESTAMP)
    OR (status = 'CLAIMED' AND claimed_until < CURRENT_TIMESTAMP)
ORDER BY created_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- For the claimed events, UPDATE status='CLAIMED',
-- claimed_until=..., attempts=attempts+1, claim_token=...
-- inside the same transaction before COMMIT.

COMMIT;
```

Notes:

- `FOR UPDATE SKIP LOCKED` is not portable SQL across all databases.
- Sample DDL needs a `claim_token` column if using fencing tokens as in the pseudocode.
- Leases must expire so another worker can pick up abandoned events.
- State transitions must be atomic, preventing a slow worker from marking success after the claim moved to another worker.
- Relays need backoff, retry limits, dead-letter/quarantine queues, and operational alerts.
- If events require per-aggregate ordering, multi-worker polling can break ordering; use per-aggregate sequencing/partitioning.

Because system requirements vary, CDC (change-data capture) can be used instead of polling to forward outbox rows to a broker. Either way, the rule stays the same: **write events in the same transaction as business data**, while network publication happens outside that transaction.

## 9. Outbox Does Not Guarantee Exactly-Once Delivery

An important scenario:

```text
T1: Relay claims event E.
T2: Relay publishes E to broker successfully.
T3: Broker returns ACK.
T4: Relay process crashes before marking E=PUBLISHED.
T5: Lease expires, another worker claims E and republishes.
```

The broker can receive **two copies of the same event E**. Outbox solves **not losing the intent to send**, yet does not guarantee duplicates will never be sent.

Therefore, designs typically aim for:

- **At-least-once delivery** for retryable work.
- **Idempotent consumers** or idempotent operations at the target service.
- **Stable Event IDs**, never generating a new ID per retry.
- **Deduplication** and state machines so side effects apply once per business rules.
- Monitoring and reconciliation to catch overdue or unprocessable events.

### 9.1. Deduplicating a Database-Updating Consumer

A consumer receiving events from a broker can use a table:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(36) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the consumer's transaction:

```text
BEGIN
  INSERT processed_message(consumer_name, event_id, ...)
  If PK conflict -> event already processed -> skip
  If insert succeeds -> update business DB
COMMIT
ACK broker after commit
```

Keep **writing the dedup marker and updating business data in the same DB transaction**. If the marker commits while the business update fails to commit, or vice versa, the consumer can still go wrong. For consumers that only call an external HTTP API, DB dedup alone does not create atomicity with HTTP, so idempotency keys/reconciliation at the target system are required.

### 9.2. Idempotency Key for Payment Gateways

Suppose each order is allowed to create a specific payment attempt with a stable ID:

```java
String idempotencyKey = paymentAttempt.getId().toString();

paymentGateway.charge(
    paymentAttempt.getAmount(),
    paymentAttempt.getPaymentMethodReference(),
    idempotencyKey
);
```

If the client times out or the relay retries, keep using the **exact same key** for the same attempt per the gateway provider's contract. Never generate a new random key on each retry, as the gateway may treat it as an independent payment request and charge again.

Check the gateway's documentation: key scope, retention window, which parameters must match, how to query status, and timeout semantics. Never assume every provider implements idempotency identically.

### 9.3. Webhook Callbacks Can Arrive Duplicated or Out of Order

Gateways often send webhooks multiple times to ensure delivery. Handling should:

1. Verify signatures and origin per provider mechanisms.
2. Identify the stable event/payment ID.
3. Deduplicate by event ID.
4. Read current business state inside a transaction.
5. Perform only valid state transitions.
6. Update payment/order atomically in the DB.
7. ACK the webhook per contract after proper processing.
8. Have a reconciliation path when callbacks are delayed/lost.

A "payment succeeded" callback must not move an order from `REFUNDED` or `CANCELLED` back to `PAID` merely because it arrived late. A state machine is a necessary safeguard.

## 10. Sagas and Waiting States for Multi-System Workflows

When a business process spans multiple systems with separate transactions, trying to wrap everything in one `@Transactional` does not work. A **Saga** breaks the flow into multiple steps with durable outcomes, each step having a local transaction and potentially a **compensating action** if a later step fails.

Order placement example:

```text
              Create order
                   |
                   v
            Order=PENDING
                   |
                   v
           Reserve inventory
                /      \
             FAIL       OK
              |          |
              v          v
         Order=FAILED   Authorize payment
                          /        \
                       FAIL        OK
                        |           |
                        v           v
                 Release inventory  Confirm order
                        |           |
                        v           v
                   Order=FAILED    Order=PAID
```

Between steps, there is no need to hold one long database transaction. Each step persists local state and commits; subsequent work is coordinated via events/outbox, jobs, or a durably backed orchestrator.

### 10.1. Compensation Is Not Absolute Rollback

If an item has already shipped, "cancelling the shipment" may not be completely doable; compensation may require creating a return workflow instead of cleanly reversing data. If a gateway already charged, compensation might be a refund, yet refunds have their own latency, fees, and failure states.

Thus sagas do not promise ACID atomicity across all systems. They steer business operations toward a **valid and recoverable final state** through well-defined state transitions, retries, and compensation.

### 10.2. Designing Time-Bounded Reservations

If needing to hold a product while awaiting payment:

- A short transaction creates an `InventoryReservation` and decreases available stock or uses a suitable constraint.
- The reservation has `expiresAt` and status `RESERVED`.
- Payment runs outside the transaction.
- When paid, a new transaction transitions the reservation to `CONFIRMED`.
- When failed/expired past deadline, a job releases the reservation via an idempotent operation.

This avoids holding **long row locks via an open transaction** while users or gateways process payments.

### 10.3. Do Not Hold Transactions Open Waiting on Users

Actions like users entering OTPs, 3-D Secure authentication, picking shipping options, or waiting for manual approval can take minutes or hours. Never keep a JPA transaction/EntityManager open across such a long "business conversation." Persist intermediate state and open a fresh transaction for each step.

## 11. Distinguishing Timeout, Failure, and Unknown Outcomes

An HTTP client timeout has at least two scenarios:

- The request never reached the server or was not processed.
- The request was processed by the server yet the response never reached the client.

Therefore, a timeout exception should generally map to **UNKNOWN** rather than assuming FAILED for operations with side effects.

```text
                    paymentGateway.charge(...)
                              |
              +---------------+---------------+
              |               |               |
              v               v               v
           Success          Declined       Timeout
              |               |               |
              v               v               v
            PAID        PAYMENT_FAILED     PAYMENT_UNKNOWN
                                                |
                                                v
                                          Query provider
                                          / webhook / retry
                                          with same idempotency key
```

Avoid loops like:

```java
for (int attempt = 0; attempt < 5; attempt++) {
    paymentGateway.charge(amount, randomUUID());
}
```

If each retry gets a new ID, multiple charges can happen. Replace with **one stable payment attempt ID**, follow gateway retry policies, and reconcile when outcomes are unknown.

### 11.1. Bounded Timeouts Are Mandatory

Even when HTTP runs outside DB transactions, requests or workers can still hang if clients lack configured timeouts.

Enforce proper limits:

- Connection timeout.
- Request/response/read timeout.
- Overall deadline.
- Retry count and exponential backoff/jitter.
- Circuit breakers to avoid cascading failures when upstreams overload.
- Bulkhead/concurrency limits per downstream.
- Idempotency on retries.

These techniques **do not replace** separating DB transactions; they complement architectural resilience.

## 12. Calling External Services for Validation: Use Caching or Snapshots When Appropriate

Some use cases must read data from another service, such as purchasing eligibility, credit scores, shipping rates, or tax rates.

Options to consider:

- Call read-only external APIs **before** the DB transaction if acceptable data staleness permits.
- Use snapshots/versions of reference data to record the exact terms applied.
- Sync reference data into the internal database via events to avoid network dependencies on hot paths.
- If invariants strictly require instantaneous consistency between two services, redesign data ownership or protocols instead of just raising transaction timeouts.

Do not do:

```java
@Transactional
public void approve(Order order) {
    lockOrderRow(order.id());

    CreditScore score = creditApi.fetch(order.customerId());
    // Holds order lock while calling external API.
    ...
}
```

If credit score is a calculation input, fetching it before locking the DB row shrinks transaction duration. Still, if DB-backed conditions can mutate concurrently, revalidate or apply concurrency control **after opening the transaction**.

## 13. JPA Flush Does Not Make External Systems Transactional

A common misconception:

```java
@Transactional
public void process() {
    entityManager.persist(order);
    entityManager.flush();

    externalClient.send(order);
}
```

The author thinks: "Once flushed, the DB wrote it, so sending externally is safe."

That is wrong because:

- `flush()` sends SQL inside the transaction, without committing yet.
- The database can still roll back.
- External side effects are not undone on rollback.
- Flush can synchronize **many pending entities**, not just `order`.
- Queries or IDENTITY may emit SQL prior to flush, still uncommitted.
- Errors can surface at commit due to deferred constraints, transaction conflicts, or other failures.

If an external message must only exist when the order commits, use an **outbox** or an after-commit mechanism matching reliability needs—never treat flush as a "mini-commit."

## 14. Transaction Propagation Is Not a Way to Hide External Calls

Some try fixing this by adding:

```java
@Transactional(propagation = Propagation.NOT_SUPPORTED)
public void callExternal() {
    externalClient.call();
}
```

When called properly via a Spring proxy, `NOT_SUPPORTED` can suspend the current transaction for the duration of the method. Yet this **does not solve atomicity**:

- The original transaction can still hold related state/locks and resources while suspended.
- After the external call, the original transaction can resume and still roll back.
- External side effects that occurred will not roll back with it.
- Self-invocation can prevent propagation from applying.
- Unit-of-work design remains muddled.

Similarly, `REQUIRES_NEW` opens an independent transaction for database work, yet **must not be used to make HTTP calls inside a new DB transaction**. It can increase connection usage and create independent commits that are hard to coordinate.

**Better approach:** structure clear service/workflow boundaries so external I/O executes **after the short DB transaction finishes**, or use an outbox/worker.

## 15. EntityManager and Lazy Loading After Separating Transactions

Moving HTTP outside transactions has a consequence: JPA entities returned outside the service can become **detached**, or `LAZY` associations may fail to load.

Example:

```java
Order order = orderCommandService.createPendingOrder(...);

// After transaction, lazy associations may not load safely:
String customerEmail = order.getCustomer().getEmail();
```

Do not solve this by **keeping the transaction open just so an HTTP client can walk the entity graph**.

Instead, construct an **immutable DTO** holding the data needed for the external call before the transaction finishes:

```java
public record PaymentRequestData(
    Long orderId,
    String paymentAttemptId,
    BigDecimal amount,
    String currency,
    String paymentMethodReference
) { }
```

The transactional service returns the DTO or writes the payload to an outbox. The orchestrator/relay uses that DTO outside the transaction without keeping `EntityManager` or lazy proxies open.

### 15.1. Do Not Send Managed Entities Straight Over a Message Broker

Message payloads should have explicit schemas/versions, IDs, and selected fields; never serialize whole entities because:

- Lazy loading can trigger extra SQL.
- Bidirectional relationships can infinitely recurse during serialization.
- Payloads leak unnecessary internal fields.
- Entity schema changes break message contract compatibility.
- The producer's persistence context does not exist at the consumer.

Outboxes should store either data sufficient for consumers or IDs backed by clear query contracts, depending on stability and business needs.

## 16. Handling Event Ordering and Valid State Transitions

Outboxes can deliver duplicates or arrive slightly out of order with multiple workers, partitions, and retries.

Suppose two events exist for the same order:

```text
OrderCreated(orderId=100)
OrderCancelled(orderId=100)
```

If a consumer receives Cancelled before Created, naive handling might return the order to PENDING after it was already CANCELLED.

Solutions:

- Include `aggregateId` in events.
- If needed, include per-aggregate sequence/version numbers.
- Use per-aggregate partition/ordering keys on supporting brokers.
- Consumers apply state transitions while checking version/current status.
- Events carry stable IDs for deduplication.
- Allow retries/reconciliation when events arrive late.
- Never assume that merely inserting event A before B guarantees workers publish A before B in every scenario.

### 16.1. Conditional State Transition Example

```java
@Transactional
public void onPaymentSucceeded(PaymentSucceeded event) {
    Order order = orders.findById(event.orderId())
        .orElseThrow();

    if (order.isPaid()) {
        return; // Appropriate duplicate handling.
    }

    if (!order.canTransitionToPaid()) {
        // Record conflict/reconciliation instead of blindly overwriting.
        throw new IllegalStateException(
            "Order status does not allow PAID"
        );
    }

    order.markPaid(event.paymentId());
}
```

This snippet needs to be paired with dedup markers and DB constraints/versions inside the transaction to stop two consumers racing. `if (order.isPaid())` in Java alone does not eliminate race conditions.

## 17. Observing in Production: What to Measure?

If you suspect the application holds transactions too long, collect measurements.

A useful dashboard includes:

| Metric | Purpose |
|---|---|
| Transaction duration p50/p95/p99 | Spot long transactions |
| JDBC connection hold duration | Understand pool pressure |
| Connection pool active/idle/pending | Detect pool exhaustion |
| DB lock waits / blocked transactions | Identify contention |
| Per-downstream call duration p95/p99 | Locate slow I/O |
| HTTP timeout/error rates | Detect unstable downstreams |
| DB deadlocks / lock timeouts | Assess long-transaction impact |
| Outbox event backlog | Track unpublished work |
| Oldest PENDING event age | Spot stuck relays |
| Outbox retry/failed/claimed-expired counts | Monitor reliability |
| Consumer dedup hit rate | Track duplicate messages |
| Oldest UNKNOWN payment age | Spot transactions needing reconciliation |
| Count of PENDING orders past SLA | Detect stalled workflows |

A trace should separate spans:

```text
HTTP POST /checkout
  ├─ DB transaction: create pending order  25 ms
  ├─ External payment call               1,200 ms
  └─ DB transaction: apply result          18 ms
```

With outbox:

```text
HTTP POST /checkout
  └─ DB transaction: order + outbox       30 ms

Outbox relay
  ├─ DB transaction: claim                10 ms
  ├─ Broker publish                       90 ms
  └─ DB transaction: mark published        8 ms
```

Numbers are illustrative. Use real traces/logs and protect sensitive data. **Never write raw payment tokens, card info, passwords, or secret-bearing payloads** into outboxes or diagnostic logs.

## 18. Testing Failure Scenarios Instead of Only Happy Paths

A design that avoids external calls while holding DB transactions must be tested for **crash and failure points**.

### 18.1. Failure Before Business Transaction Commit

Configure a DB constraint making `createOrder` or `insertOutbox` fail.

**Expected:** Neither the order nor the outbox row commits. The relay must not publish a rolled-back event.

### 18.2. Crash Immediately After Commit

Simulate the process stopping right after the order + outbox transaction commits yet before the relay runs.

**Expected:** When the worker restarts, it still finds the committed outbox event and processes it.

### 18.3. Broker Rejects or Times Out

Relay claims an event, then the broker returns a network error.

**Expected:** The event is not falsely marked succeeded; it retries with backoff/lease and eventually routes to dead-letter/quarantine if policy limits are exceeded.

### 18.4. Broker ACKs Then Relay Crashes Before Marking

**Expected:** The event may be re-sent; consumer dedup or idempotency keys prevent business side effects from applying twice.

### 18.5. Duplicate Callback Arrives

Gateway sends PaymentSucceeded with the same event ID twice.

**Expected:** The order transitions state once per rules, and the dedup marker/constraint is recorded atomically.

### 18.6. Late Callback Arrives

Order timed out and moved to CANCELLED; PaymentSucceeded arrives later.

**Expected:** Do not blindly overwrite status. Follow reconciliation/refund/compensation workflows per state machine.

### 18.7. Concurrent Inventory Contention

Two transactions both try reserving the last unit of stock.

**Expected:** DB constraints, conditional updates, versions, or locks protect the invariant even without holding transactions during gateway calls.

### 18.8. Transaction Timeout

Simulate slow downstream and trace transaction lifespan.

**Expected:** External calls reside outside the business DB transaction. If the client still waits synchronously, total request latency may be long, yet DB transactions do not wait on the network in the same way.

## 19. Design Options and Trade-Offs

| Solution | Holds DB Tx During External Call? | Advantages | Limitations |
|---|---|---|---|
| Calling HTTP inside `@Transactional` | Potentially yes | Simple code | Long locks/pool hold; not atomic with HTTP |
| Read-only external API before DB tx | No | Separates network latency from DB | Reference data may grow stale; needs revalidation |
| Commit tx A, call HTTP, tx B updates | Does not hold tx A | Clear, suits small workflows | Crash between steps needs recovery |
| `@TransactionalEventListener(AFTER_COMMIT)` | Not during pre-commit DB writes | Does not send if DB rolls back | In-memory callback can be lost on crash |
| Transactional outbox + relay | Not in business DB tx | Durable send intent, retryable | More complex; at-least-once, needs dedup |
| Saga / state machine | Short tx per step | Handles multiple systems, compensation | Eventual consistency, more states |
| Distributed/XA tx if all resources truly support it | Protocol-dependent | Can coordinate certain resources | Cost/support/availability limits; HTTP usually not XA |

**There is no single choice for every use case.** Best-effort email notifications may accept after-commit; payments and inventory fulfillment require durable states, idempotency, and reconciliation; read-only reports may call external APIs before a transaction without needing an outbox.

## 20. Common Misconceptions and Fixes

### 20.1. "`@Transactional` will roll back the HTTP call too"

**False.** A DB transaction does not coordinate rollback of external HTTP services. Use proper distributed protocols/compensation/idempotency.

### 20.2. "If HTTP is slow, just increase transaction timeout"

**Does not fix the root cause.** Larger timeouts let transactions hold resources even longer. Separating external I/O and keeping transactions short is usually a better architectural fix.

### 20.3. "Flush succeeded, so paying now is safe"

**False.** Flush has not committed; commit can still fail.

### 20.4. "Calling external systems inside a transaction guarantees atomicity"

**False for standard HTTP.** DB transactions and external services do not automatically share commit/rollback.

### 20.5. "Moving the HTTP call to an `@Async` method solves it"

**Insufficient.** If the job sits only in an in-memory queue, crashes lose work; async tasks can also start before commit if scheduled mid-transaction. Use proper after-commit boundaries or outbox when durability is required.

### 20.6. "After-commit listeners never lose events"

**False.** Processes can die after commit yet before the listener runs. Outboxes persist send intent much more reliably.

### 20.7. "Outbox guarantees exactly-once"

**False.** A relay crash after publishing yet before marking can cause duplicate publishes. Consumers/idempotency must handle duplicates.

### 20.8. "Having an event ID eliminates the need for DB dedup"

**False.** An event ID enables identification, yet consumers must persist/check it properly alongside business changes to prevent duplicate processing.

### 20.9. "Payment timeout means not charged"

**False.** The outcome may be UNKNOWN. Query the gateway/webhooks/idempotent retry/reconcile.

### 20.10. "Just committing Transaction A and calling HTTP is reliable"

**Insufficient when zero-loss is required.** Crashes between commit and the external call can still drop work. Persistent jobs/outboxes or workflow recovery are needed.

### 20.11. "Keeping `@Transactional` with `NOT_SUPPORTED` on a helper solves everything"

**False.** Suspending a transaction does not prevent DB rollback after an external side effect, locks/resources may remain held, and self-invocation can bypass proxies.

### 20.12. "Every DB transaction locks every row immediately at begin"

**False.** Locking depends on SQL, isolation, and database. Still, long transactions extend how long held resources/locks remain occupied.

### 20.13. "Using `REQUIRES_NEW` to call HTTP is safe"

**False.** `REQUIRES_NEW` coordinates a new DB transaction; HTTP still does not become atomic with the DB and may add connection pressure.

### 20.14. "Sending a message right after `entityManager.persist` guarantees the row exists"

**False.** `persist` might not have INSERTed yet; the transaction has not committed. Consumers may read before visibility or the order may later roll back.

### 20.15. "`@PostPersist` callback is a post-commit signal"

**False.** It is a lifecycle callback, not a transaction-committed event.

### 20.16. "Updating webhook results does not need a transaction"

**False.** Deduplicating, checking status, and updating order/payment must be atomic in the DB per business rules.

### 20.17. "Retrying HTTP with a new random key is harmless"

**False for side effects like charges.** It can trigger multiple real payment requests. Use a stable key for the same logical operation.

### 20.18. "Outbox relay publishing while holding `SELECT FOR UPDATE` locks is fine"

**Avoid this.** It recreates long-running transactions inside the worker. Claim and commit fast, then publish outside the transaction.

### 20.19. "Using JPA entities as payloads lets workers use lazy associations"

**False.** Workers/other processes have no access to the old persistence context. Store explicit DTO/schema payloads.

### 20.20. "Shortening transaction duration alone prevents double booking"

**Insufficient.** Concurrency invariants must still be protected via versions, constraints, conditional SQL, or locks within the short transaction.

### 20.21. "Returning HTTP 200 after commit means the whole saga finished"

**Not necessarily.** If payment/fulfillment runs asynchronously, the API should reflect current status and provide progress tracking; `202 Accepted` or a status endpoint may fit better depending on the contract.

## 21. Safe Design Process for a JPA Operation with External I/O

You can follow these steps:

1. **List all operations**: which are DB DML, which call external systems, and which are pure in-memory computation?
2. **Identify invariants** that must be atomic in one database: e.g., creating order and reservation, updating internal balances, recording payment attempt.
3. **Keep short transactions** tightly around only the DML needing atomicity. Avoid delays, sleeps, HTTP, emails, file uploads, and user waits.
4. **Classify external calls**: read-only, best-effort notification, or financial/hard-to-reverse side effects.
5. **Select workflow**: external reads before tx; after-commit for acceptable best-effort tasks; outbox/saga for work that must survive crashes.
6. **Persist durable states** for pending, failed, or unknown outcomes.
7. **Define retries/idempotency** with stable event IDs, payment attempt IDs, or operation keys.
8. **Ensure race-condition safety** via constraints, optimistic/pessimistic locking, or conditional updates inside the short transaction.
9. **Design reconciliation and compensation** when external succeeds yet a later DB step fails.
10. **Monitor metrics**: transaction duration, pool usage, lock waits, outbox backlog, retries, unknown payments.
11. **Test crash points**: before/after commit, after publish before mark, duplicate or late callbacks.
12. **Document API semantics**: when responses are synchronous, what PENDING/PAID/FAILED/UNKNOWN mean, and how clients check status.

Decision flowchart:

```text
             Need to call an external system?
                       |
                       v
             Read-only call, no side effects?
                 /                    \
               Yes                     No
                |                      |
                v                      v
      Can call before tx?      Can work be lost
         /       \              after commit?
       Yes        No               /         \
        |         |              Yes          No
        v         v               |           |
      Call,    Split or           v           v
     validate  snapshot      AFTER_COMMIT  Outbox + relay
     in tx     appropriately   fits        + idempotency
                                              |
                                              v
                                      Multiple steps/services?
                                         /          \
                                        No          Yes
                                        |            |
                                        v            v
                                      Retry       Saga / state
                                      + dedup     machine +
                                                  compensation
```

If an external side effect is irreversible, both "call before transaction" and "call after transaction" approaches must account for crashes and partial failures. For financial domains, provider idempotency, payment states, webhook verification, and reconciliation are core design elements.

## 22. Guided Practice Exercises

### Exercise 1: Spotting a Long-Running Transaction

```java
@Transactional
public void createOrder(CheckoutCommand command) {
    orderRepository.save(Order.from(command));
    shippingClient.calculateShipping(command.address());
}
```

**Question:** What is the risk if the shipping API takes 5 seconds?

**Hint:** The DB transaction stays open during the external call, potentially holding connections/locks/snapshots and increasing latency/contention. If only fetching a shipping quote, consider calling the shipping API before the transaction and validating relevant data when writing to the DB.

### Exercise 2: Flush and Email

```java
em.persist(user);
em.flush();
mailClient.sendWelcome(user.getEmail());
```

**Question:** Why can this still send an erroneous email?

**Hint:** Flush does not commit. The transaction can roll back after the email is already sent.

### Exercise 3: After-Commit Callback

A service publishes events via Spring `@TransactionalEventListener(AFTER_COMMIT)`.

**Question:** What happens on a crash right after commit yet before the listener runs?

**Hint:** The event may never be published; if durability is required, save an outbox event in the same transaction.

### Exercise 4: Outbox Atomicity

A transaction creates Order and writes OutboxEvent in the same database.

**Question:** If the transaction rolls back, what should the relay see?

**Hint:** It must see neither the rolled-back order nor outbox row. Both rows must commit together or neither commits.

### Exercise 5: Crash After Publish

The relay publishes an event and crashes before marking `PUBLISHED`.

**Question:** What happens on retry?

**Hint:** It can publish a duplicate. Consumers need dedup/idempotency keyed by the stable event ID.

### Exercise 6: Payment Timeout

`paymentGateway.charge(...)` times out.

**Question:** Should you automatically mark `PAYMENT_FAILED`?

**Hint:** Not necessarily. The request may already have been processed at the gateway. Use `PAYMENT_UNKNOWN`, query status/webhooks, and retry with the same idempotency key per gateway contract.

### Exercise 7: Bad Retry

```java
for (int attempt = 0; attempt < 3; attempt++) {
    gateway.charge(
        amount,
        UUID.randomUUID().toString()
    );
}
```

**Question:** What is the risk and how to fix it?

**Hint:** Using a different key each time can be treated as a new charge. Use a fixed key for one payment attempt with conditional retry logic.

### Exercise 8: Why Not Hold `SELECT FOR UPDATE` While Publishing?

A worker locks 100 outbox rows via SQL and sends 100 HTTP requests before COMMIT.

**Hint:** Transactions/locks remain open across network calls, causing contention just like the original anti-pattern. Claim briefly with a lease, commit, publish outside the DB transaction, then mark results in a new transaction.

### Exercise 9: Two Requests Ordering the Last Item

Inventory has 1 left. Two requests both read stock=1 before opening a transaction and then place orders.

**Question:** Is separating external calls out of transactions enough to avoid overselling?

**Hint:** No. Protect the invariant via conditional updates/locking/versions/constraints inside the short transaction.

### Exercise 10: Interrupted Saga

Payment succeeded, yet updating Order=PAID fails due to a DB outage.

**Question:** How does the system recover?

**Hint:** Maintain payment attempt IDs and durable state, webhooks/reconciliation, idempotent update retries; if completion is impossible, compensate per policy.

### Exercise 11: Lazy Loading After Transaction

An orchestrator receives a detached JPA Order and calls `order.getCustomer().getEmail()` to send an email.

**Question:** Why is this risky and what replaces it?

**Hint:** LAZY associations may fail to load, and holding EntityManager open to prevent errors creates new issues. The transactional service should return a DTO/payload containing needed data before ending the context.

### Exercise 12: `@Transactional` and Self-Invocation

A `@Transactional` method is called from another method in the same Spring bean without going through a proxy.

**Question:** Can it create the transaction as expected?

**Hint:** In common proxy-based Spring, self-invocation does not apply the interceptor. Separate transactional services or use proper framework transaction boundaries.

### Exercise 13: Guaranteeing Notification Delivery

Requirement: "Once an order commits, every order must eventually have a notification event processed, even if the app restarts."

**Question:** Is a standalone `AFTER_COMMIT` callback sufficient?

**Hint:** No. Transactional outbox + relay/retries with consumer dedup handles post-commit crash gaps much better.

### Exercise 14: External Read Before Transaction

A service calls a tax API for a quote, then creates an Invoice.

**Question:** Can the quote become stale?

**Hint:** Yes. Control versions/validity windows and revalidate database invariants needing consistency inside the transaction.

### Exercise 15: Operational Metrics

Outbox backlog keeps growing while DB transaction p95 stays low.

**Question:** Where might the bug be?

**Hint:** The relay or broker/gateway is slow/failing, lease/retry settings are wrong, or consumers cannot keep up. Inspect event age, attempts, publish latency, worker count, and dead-letter queues.

## 23. Final Reference Table

| Concept | Key Point to Remember |
|---|---|
| Database transaction | Atomic commit/rollback within coordinated DB resources |
| External HTTP call | Does not automatically roll back with a database transaction |
| Long-running transaction | Can increase lock waits, pool pressure, and conflicts |
| `EntityManager.flush()` | Synchronizes SQL, **does not commit** |
| `@Transactional` | Framework transaction boundary; does not turn HTTP into XA |
| AFTER_COMMIT callback | Does not run before commit, yet not necessarily crash-durable |
| Transactional outbox | Writes business data and send intent in the same DB transaction |
| Relay | Short claim, send outside DB tx, mark result in new tx |
| At-least-once delivery | Duplicates possible; requires idempotency |
| Idempotency key | Identifies one logical operation across retries |
| Saga / state machine | Coordinates multiple local transactions and compensation |
| Payment timeout | May be UNKNOWN, do not assume FAILED |
| Optimistic locking / constraints | Protect invariants under concurrent requests |
| DTO / event payload | Never ship managed JPA entities/proxies across processes |
| Observability | Measure transaction duration, locks, pools, backlog, retries, and unknown outcomes |

**Conclusion:** When a JPA flow must call external systems, **keep the database transaction short**, finish the changes needing atomicity, and execute network I/O outside that transaction. However, merely "moving HTTP outside `@Transactional`" is insufficient for operations with side effects and zero-loss requirements: you need **durable states, retries, idempotency, reconciliation, and sometimes compensation**. For events that must be emitted reliably, **transactional outbox** bridges business data commits with external work without holding DB transactions open across network waits. This design cuts down resource contention, limits cascading failures, and keeps business state transparent when distributed systems encounter faults.
