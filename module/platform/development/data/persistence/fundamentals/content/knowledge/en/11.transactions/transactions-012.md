# Limits of Local Transactions When Multiple External Resources Are Involved

A database transaction helps a Java application modify multiple tables under the rule *all succeed or all fail*. Yet in a real feature, the application often also calls HTTP APIs, sends messages via a message broker, uploads files to object storage, calls a payment gateway, or sends emails. Those operations **do not automatically become part of the database transaction** simply because they are invoked inside a method annotated with @Transactional.

This lesson belongs to the **Transactions** chapter of the DATA_PERSISTENCE_FUNDAMENTALS module. Its goal is understanding the guarantee boundaries of persistence in Java, recognizing inconsistent states when a system involves multiple resources, and choosing coordination mechanisms that fit business requirements.

## 1. Learning Outcomes

After this lesson, learners can:

- Accurately identify which resources a local transaction protects.
- Explain why committing or rolling back one database cannot automatically undo HTTP calls, emails, message brokers, or an independent database.
- Point out failure windows when a system both persists data and emits events, including cases where execution succeeded yet no response was received.
- Distinguish distributed XA/2PC transactions from eventual consistency strategies such as transactional outbox and Saga.
- Design Java flows with idempotency, retries, business state tracking, and failure observability.
- Choose an approach based on required atomicity, operational cost, and recoverability of the task.

## 2. What Does a Local Transaction Guarantee?

Consider a JDBC transaction:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // All SQL statements use the same connection and transaction.
        insertOrder(connection, order);
        insertOrderItems(connection, order.items());
        decreaseAvailableStock(connection, order.items());

        connection.commit();
    } catch (Exception ex) {
        connection.rollback();
        throw ex;
    }
}
~~~

If all operations above belong to the same valid database transaction, on a successful commit the changes are recorded together; on a successful rollback they do not become committed data. This atomicity also depends on the database's transactional capabilities, connection configuration, and specific DBMS constraints. It is no substitute for concurrency handling, isolation level selection, and business-correctness checks.

**Typical scope:** one JDBC connection to one database, or one transaction manager coordinating operations of the same transactional resource. Multiple tables and multiple SQL statements on the same connection can share one transaction; two independent connections, two different databases, or an HTTP service do not automatically share a transaction.

Spring typically creates transaction boundaries through proxies and a transaction manager:

~~~java
@Service
public class OrderService {
    private final OrderRepository orderRepository;
    private final OrderItemRepository itemRepository;

    public OrderService(
            OrderRepository orderRepository,
            OrderItemRepository itemRepository) {
        this.orderRepository = orderRepository;
        this.itemRepository = itemRepository;
    }

    @Transactional
    public void createOrder(Order order) {
        orderRepository.save(order);
        itemRepository.saveAll(order.items());
    }
}
~~~

With proper configuration so both repositories use the same transaction manager and same data source, writes to the same database are coordinated within that transaction. However, **@Transactional does not create a global transaction** for every object or service invoked from the method.

Limits to remember:

| Resource or Action | Automatically Rolls Back with JDBC Transaction? | Explanation |
|---|---|---|
| Two tables in the same database via the same transaction | Yes, provided the DBMS supports it | Same DB transaction; still requires handling isolation and commit failures |
| Query from another repository using the right transaction manager | Usually yes | Depends on configuration, propagation, and sharing the same resource |
| A second database with its own transaction manager | No | Two independent commits/rollbacks unless a distributed coordination mechanism exists |
| Sending messages to Kafka/RabbitMQ or another broker | No | Brokers have their own acknowledgment protocols and transaction mechanisms |
| Calling a payment API over HTTP | No | A DB transaction cannot control the payment gateway's state |
| Storing or deleting objects on an object storage service | No | Storage APIs have separate success/failure semantics |
| Sending emails, SMS, or webhooks | No | External actions may already have reached recipients even if DB rolls back |

Even when multiple services use the term "transaction," the shared name **does not** mean they share a single transaction coordinator.

## 3. Example: Creating an Order, Updating the DB, and Publishing an Event

An ordering feature needs to:

1. Write the order record into the database.
2. Send an OrderCreated event so another service reserves inventory.
3. Return the result to the user.

An implementation that looks reasonable:

~~~java
@Transactional
public UUID createOrder(CreateOrderCommand command) {
    UUID orderId = UUID.randomUUID();
    orderRepository.insertPending(orderId, command.customerId());

    eventPublisher.publish(new OrderCreated(orderId));
    return orderId;
}
~~~

Suppose orderRepository uses PostgreSQL while eventPublisher uses a message broker. The actual sequence is:

~~~text
Begin DB transaction
  |
  +-- INSERT orders                            [uncommitted]
  |
  +-- PUBLISH OrderCreated to broker           [independent side effect]
  |
  +-- Method returns
  |
  +-- Transaction manager COMMITs DB
~~~

Notice that **commit happens when the @Transactional method returns**, not right after INSERT. If the broker receives the event and then the DB commit fails, the system has an event for an order that does not exist in committed state. A fast consumer could even read the event **before** the DB transaction commits and fail to find the order.

Moving publish to "after commit" only removes one failure mode while creating another: the DB commits, and the application crashes before publishing. What must be resolved is that **two systems with two commit points cannot be merged into one atomic action by ordinary call ordering**.

### 3.1. Critical Failure Windows

| Order and Timing of Failure | Observable State | Problem |
|---|---|---|
| Publish first, DB rolls back or commit fails | Event received, order never committed | Consumer acts on non-existent data |
| DB commits first, process dies before publish | Order exists, no event | Other services never know an order needs processing |
| DB commits first, publish returns error | Order exists, unknown whether broker received it | Status cannot be deduced from the exception alone |
| Broker receives event, ACK reply is lost | Event exists, yet app thinks it failed | Retries may cause duplicate publishes |
| Consumer writes change and dies before ACK | Change committed, broker may redeliver | Consumer must tolerate duplicate delivery |
| DB commit succeeds, HTTP response to client is lost | Order exists, client does not know | Client retries may create extra orders without an idempotency key |

The common thread is that **external outcomes can be ambiguous**. A timeout proves the caller did not receive a reply in time; it does not prove the operation on the receiving side did not happen.

## 4. Why Do Simple Workarounds Usually Fail?

### 4.1. Calling External Systems Directly Inside @Transactional

~~~java
@Transactional
public void placeOrder(Order order) {
    orderRepository.insert(order);
    paymentClient.charge(order.payment());
}
~~~

If charge succeeds yet the DB commit fails, the payment is not automatically refunded. Conversely, a hanging charge causes the DB transaction to hold connections or locks throughout the network wait, pressuring the pool and increasing conflict risk.

A mid-flight network error leaves the charge outcome uncertain. Retrying without idempotency can charge twice.

### 4.2. Merely Moving the Call to afterCommit

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreated event) {
    broker.publish(event);
}
~~~

This approach avoids publishing before the DB transaction commits. However, after DB commit, the callback can still fail, the process can still crash, or the broker can receive the message while the acknowledgment is lost. An in-memory callback is not a durable queue and does not solve lost events.

**afterCommit fits when the side effect is optional or backed by another durable recovery mechanism.** If an event must be emitted reliably, store the intent to publish in a durable resource within the same DB transaction.

### 4.3. Wrapping Errors in try/catch and Continuing

~~~java
@Transactional
public void placeOrder(Order order) {
    orderRepository.insert(order);

    try {
        broker.publish(new OrderCreated(order.id()));
    } catch (RuntimeException ex) {
        log.warn("Publish failed", ex);
    }
}
~~~

This allows the DB to commit while the event goes unsent. It hides a state that needs recovery. Conversely, merely throwing an exception when the broker errors does not guarantee rollback will erase events published in prior calls either.

### 4.4. Assuming Retries Are Always Safe

Retries handle transient errors **only when the operation can be safely repeated**. For example, resending "deduct 100,000 VND" is not the same as resending "confirm payment with paymentRequestId=X." Before retrying, determine the request identifier, already-executed state, receiver API policy, and attempt limits.

## 5. Solution Approaches and Their Limitations

| Approach | Guarantees Achieved | Trade-offs / Limitations | Best Fit When |
|---|---|---|---|
| Single DB transaction | Atomic within one DB transaction | Does not cover HTTP, brokers, or other storage | All changes reside in the same database |
| XA / Two-Phase Commit (2PC) | Coordinates commit across compatible resource managers, if properly configured | Coordinator, logs, in-doubt states, blocking risk, operational cost; not arbitrarily applicable to external APIs | Atomicity is required across XA-capable systems and complexity is acceptable |
| Transactional outbox | Business change and event-publish intent recorded atomically in one DB | Events published asynchronously, may duplicate; requires worker, observability, idempotent consumers | DB + message broker, requiring no lost events after commit |
| Saga | Coordinates multiple local transactions with compensating steps on failure | Eventual consistency; compensation does not always restore exact prior state | Multi-service/multi-resource business flows that can be compensated |
| Idempotency + retry + reconciliation | Enables safe repetition and recovery of indeterminate outcomes | Requires storing keys, status, retry limits, and manual exception handling | Most payment APIs, webhooks, consumers, and external integrations |
| Reservation / intermediate states | Avoids declaring completion before critical steps finish | Users may see PENDING/PROCESSING; requires timeouts and reclamation | Orders, inventory, multi-step payments |

No option turns all external side effects into a single transaction in the ACID sense. Design must clearly specify **what is guaranteed immediately at commit and what converges afterward**.

## 6. Transactional Outbox: Tying Events to the DB Commit

### 6.1. Core Idea

Instead of writing to the DB and calling the broker inside one method, store both **business data** and an **event-to-publish record (outbox)** in one transaction of the same database. An independent dispatcher process reads the outbox and publishes to the broker.

~~~mermaid
flowchart LR
    A["Java API"] --> B["DB transaction"]
    B --> C["orders"]
    B --> D["outbox_events"]
    D --> E["Outbox dispatcher"]
    E --> F["Message broker"]
    F --> G["Consumer"]
    G --> H["Consumer's local transaction"]
~~~

Both orders and outbox_events must reside in the same DB transaction. Only on a successful commit do both the order record and the pending event exist together. On rollback, both disappear.

### 6.2. Illustrative Schema

Example using PostgreSQL:

~~~sql
CREATE TABLE orders (
    id          uuid PRIMARY KEY,
    customer_id bigint NOT NULL,
    status      text NOT NULL
                CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id      uuid PRIMARY KEY,
    aggregate_id  uuid NOT NULL,
    event_type    text NOT NULL,
    payload       jsonb NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    published_at  timestamptz
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
~~~

A null published_at indicates the record still needs publishing. Larger systems can add attempt_count, next_attempt_at, lease_until, last_error, and event version/schema metadata. Those fields coordinate retries and failure visibility; they do not alter the atomicity of the initial transaction.

To prevent creating multiple orders when clients retry after timeouts, APIs should use a **stable idempotency key** and a UNIQUE constraint matching business scope (such as tenant_id + request_key). The minimal example below accepts a stable orderId from the caller; it does not yet implement full logic to return the prior result of an already-processed request.

### 6.3. Writing Order and Outbox in the Same Local Transaction

~~~java
@Service
public class OrderApplicationService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderApplicationService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID createPendingOrder(UUID orderId, long customerId) {
        String payload;
        try {
            payload = mapper.writeValueAsString(Map.of(
                "orderId", orderId.toString(),
                "customerId", customerId
            ));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize OrderCreated", ex);
        }

        jdbc.update(
            "INSERT INTO orders(id, customer_id, status) VALUES (?, ?, 'PENDING')",
            orderId, customerId
        );

        jdbc.update(
            """
            INSERT INTO outbox_events(event_id, aggregate_id, event_type, payload)
            VALUES (?, ?, 'OrderCreated', ?::jsonb)
            """,
            UUID.randomUUID(), orderId, payload
        );

        return orderId;
    }
}
~~~

The example assumes Spring manages transactions for the same DataSource used by JdbcTemplate and the method is invoked through the @Transactional proxy. Runtime exceptions roll back the transaction per Spring defaults. If only the order INSERT succeeds while the outbox INSERT fails, **no committed order record exists** once rollback executes.

Understand the guarantee clearly: "if the order committed, the outbox record also committed"—**not yet** "the broker definitely received the event by the time the API returns." Publishing still requires a separate recovery component.

### 6.4. Dispatcher and Remaining Failure Windows

A dispatcher operates in a loop:

1. Fetch unpublished outbox records and **claim** a batch in a short transaction; use appropriate locking/lease mechanisms so multiple workers do not repeatedly pick the same records.
2. Commit the claim, then publish to the broker **outside** the DB transaction, carrying a fixed event_id.
3. After receiving publish confirmation from the broker, use another DB transaction to update the published status.
4. If timeouts occur, the dispatcher crashes, or publishing fails, let the lease expire and retry with appropriate backoff and retry limits.

Flow example:

~~~text
DB COMMIT (order + outbox)
       |
       v
Dispatcher reads/claims event_id = E
       |
       v
Broker receives E ------> ACK
       |                   |
       |                   v
       |             DB marks published
       |
       +--- If ACK is lost or worker dies:
                    E may be published again
~~~

Because the broker may have received E before the dispatcher crashed or before the ACK was lost, an outbox **does not guarantee publish-exactly-once**. Typical designs target **at-least-once** post-commit delivery, assuming the dispatcher keeps running, failures are recoverable, records are durably stored, and retry flows are implemented properly.

Avoid holding a DB transaction open while waiting on the broker whenever possible, because network wait times increase connection/lock retention. Lease-based claiming must handle contention, lease duration, clocks, and slow workers; if two workers process one event, consumers must still tolerate duplicates.

**A common misconception:** setting published_at to the current timestamp *before* publishing to prevent duplicates creates a risk of permanently losing events if the process dies between the two steps. Updating after ACK accepts potential duplicates to avoid marking an unsent message as delivered.

### 6.5. Why Can't You Rely on a Broker's "Exactly Once"?

Some platforms offer transactions and exactly-once semantics within a bounded scope, such as coordinating writing and consuming records inside the broker ecosystem. That does not automatically guarantee a Java application's DB operations or HTTP calls to other services execute only once. Always check the exact **boundary of the guarantee**: broker, database, consumer, or overall business side effect.

## 7. Idempotent Consumer: Re-Receiving Events Without Repeating Effects

Consumers must assume the broker can redeliver the same event. A common approach is creating a table recording processed event IDs with a UNIQUE or PRIMARY KEY constraint. Record the ID and apply the business update in the **same local transaction** on the consumer's database.

~~~sql
CREATE TABLE processed_messages (
    consumer_name text NOT NULL,
    event_id      uuid NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id uuid PRIMARY KEY,
    status   text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
~~~

Java JDBC example in the inventory service:

~~~java
@Service
public class InventoryEventHandler {
    private final JdbcTemplate jdbc;

    public InventoryEventHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void handleOrderCreated(UUID eventId, UUID orderId) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_messages(consumer_name, event_id)
            VALUES ('inventory', ?)
            ON CONFLICT DO NOTHING
            """,
            eventId
        );

        if (inserted == 0) {
            return; // This event was already processed successfully earlier.
        }

        jdbc.update(
            """
            INSERT INTO inventory_reservations(order_id, status)
            VALUES (?, 'REQUESTED')
            ON CONFLICT (order_id) DO NOTHING
            """,
            orderId
        );
    }
}
~~~

If an error occurs after INSERT into processed_messages and before writing the reservation, the whole transaction rolls back, giving the event another chance to be processed. If both committed yet the consumer's ACK to the broker was lost, redelivery hits the existing primary key and does not repeat changes.

The pattern above handles **duplicate event_id**, yet does not solve every problem: distinct event IDs with the same business meaning, out-of-order events, insufficient stock, or concurrent updates. A unique order_id constraint prevents multiple reservations for one order; deducting actual item quantities still needs dedicated concurrency logic and business rules.

If a consumer makes an external HTTP call, the consumer's DB transaction does **not** cover that HTTP call either. Then an outbox or target-system idempotency is needed again for the next hop.

## 8. Saga: Coordinating a Process Across Multiple Resources

An outbox ensures event-publish intent is not lost in the DB. However, a business request often spans multiple tasks across different services:

- Create order in Order Service.
- Reserve inventory in Inventory Service.
- Authorize or hold payment in Payment Service.
- Confirm order and notify user.

A single local transaction cannot span all steps. **Saga** models them as a sequence of local transactions; each completed step records state and triggers the next step. If a step fails, the system invokes **compensating actions** to reduce or reverse prior effects when business rules allow.

~~~mermaid
flowchart TD
    A["Order: PENDING"] --> B["Reserve inventory"]
    B -->|Succeeded| C["Authorize payment"]
    B -->|Failed| F["Order: CANCELLED"]
    C -->|Succeeded| D["Order: CONFIRMED"]
    C -->|Failed| E["Release inventory"]
    E --> F
    C -->|Unknown outcome| G["WAITING_RECONCILIATION"]
    G --> H["Check Payment status"]
    H -->|Authorized| D
    H -->|Not authorized or failed| E
~~~

The diagram simplifies error branches: in practice, if reservation or payment status cannot be confirmed, the system must continue reconciling or escalate to operational intervention rather than guessing success/failure.

### 8.1. Compensation Is Not DB Rollback

A DB rollback can undo uncommitted changes. Compensation is a **new business action**, for example:

| Already Executed | Possible Compensating Action | Limitations |
|---|---|---|
| Reserved 2 items in inventory | Release reservation | Reservation already expired or stock state changed |
| Authorized a payment | Void authorization | Payment gateway has specific conditions and time windows |
| Captured funds | Refund | May take time, incur fees, or fail |
| Created draft document on storage | Delete draft | File may already have been read or copied by others |
| Sent confirmation email | Send correction email | Cannot reliably retract an already delivered email |

Because compensation can fail, the system needs retries, state persistence, and alerts for human intervention when required. Never claim a Saga guarantees atomic rollback like a DB transaction.

### 8.2. Orchestration or Choreography?

**Orchestration:** a coordinator decides the next step and persists workflow state. This provides clear visibility of the whole flow, timeouts, and compensation, though the coordinator must be built durably and recover after restarts.

**Choreography:** services react to each other's events. This reduces centralized coordination, yet flows easily become hard to trace with multiple branches, delayed or duplicate events, and distributed responsibility for triggering compensation.

Both require workflow identifiers, idempotent handlers, timeouts, state versions, and observability. Choose based on process complexity and how the operations team manages failures, not merely the number of services.

## 9. XA and Two-Phase Commit: When Is It Actually Appropriate?

Another option is a distributed transaction with a coordinator, commonly based on XA/2PC among resource managers supporting the protocol.

### Phase 1: Prepare

The coordinator asks each resource to prepare to commit. Each resource reports whether it can commit and retains enough information to complete afterward.

### Phase 2: Commit or Rollback

If all agree, the coordinator decides to commit; if any participant cannot prepare, the coordinator requests rollback per protocol rules.

~~~text
             Coordinator
             /          \
       Prepare         Prepare
          |                |
     Database A        Database B
          |                |
        Ready            Ready
             \          /
               Commit
~~~

When configured correctly, XA coordinates protocol-supporting resources rather than doing two independent commits manually. However:

- It requires a transaction manager, compatible resource managers, and real XA configuration; adding @Transactional is not enough.
- Holding prepared states and recovering in-doubt transactions when the coordinator or network fails can cause blocking and operational difficulty.
- It adds overhead in connections, logs, timeouts, and fault tolerance when extending distributed transactions.
- Typical HTTP APIs, email, and many external systems are not XA resources.
- Even when both DB and broker support transactions individually, confirm **they support coordination within the same protocol/scope** before promising atomicity.

XA can make sense in systems needing strong atomicity across supporting resources where the operations team can meet those demands. For most service workflows mixing payments, HTTP, and notifications, explicit state design with retries and compensation is usually more practical.

## 10. Designing Business States When Outcomes Cannot Be Concluded Immediately

Suppose an order-creation API triggers payment through an external provider. If the payment API times out, the system does not know whether the payment was accepted or not.

Do not do this:

~~~text
HTTP timeout -> assume payment failed -> create new request with a different ID
~~~

Instead, use a **stable paymentRequestId** and a state machine capturing uncertainty:

~~~text
PENDING_PAYMENT
      |
      +--> PAYMENT_IN_PROGRESS
                 |
                 +--> AUTHORIZED --> CONFIRMED
                 |
                 +--> DECLINED --> CANCELLED
                 |
                 +--> UNKNOWN --> RECONCILING
                                       |
                            provider status lookup / webhook
                                       |
                        AUTHORIZED or DECLINED
~~~

Rules to follow:

1. Each payment request has a stable ID/idempotency key, reused across retries per provider support.
2. Persist local state before/after the call within appropriate transaction boundaries; never hold DB locks while waiting on HTTP.
3. Verify indeterminate outcomes via lookup APIs, authenticated webhooks, or reconciliation reports.
4. Duplicate, late, or out-of-order callbacks must be handled via version checks and valid state transitions.
5. Upon reaching a final state, emit events via outbox if other services need to know; do not rely on a transient in-RAM callback.

**Business correctness matters more than immediate answers.** A PENDING result with a tracking ID and reconciliation mechanism can be safer than returning "success" or "failure" without sufficient evidence.

## 11. Common Multi-Resource Scenarios

### 11.1. Two Independent Databases

~~~text
Service -> DB A: commit customer
        -> DB B: commit profile
~~~

If DB A commits successfully while DB B fails, DB A's local transaction cannot undo itself automatically. If both parts must stay strictly synchronized immediately and infrastructure supports it, evaluate XA/2PC; if eventual consistency is acceptable, use intermediate states, outbox and retries, or a Saga.

In Java, two @Transactional annotations with two independent transaction managers do not create atomicity between them either. Select transaction managers and propagation explicitly; avoid inferring from annotations.

### 11.2. DB and Object Storage

An application must store document metadata in a DB and upload the file to object storage. If upload succeeds while the DB rolls back, an orphan file remains. If DB commits first and upload fails, metadata points to a non-existent file.

Mitigation pattern:

- Create an UPLOADING/PENDING record and assign an upload ID.
- Upload to a staging area with a deterministic object key.
- Verify the object exists and is valid, then update to READY in a local DB transaction.
- Run a job to clean up orphan/expired files and reconcile metadata against objects by identifier.
- If notifying other services, emit the READY event only via outbox inside the same transaction updating status to READY.

Deleting files after timeouts or failures must consider whether others have already referenced them and retention policies.

### 11.3. DB and Sending Email

An email already sent cannot be rolled back along with a database. If email is a critical post-commit step, write the intent into an outbox and let a worker send after commit; use a message ID or business key to reduce duplicate sends if the provider supports it. Even so, timeouts after sending can still lead to duplicates, and email retraction is not guaranteed.

For purely informational emails where occasional failure is tolerable, afterCommit or a looser queue may suffice; clarify the desired guarantee level.

### 11.4. Database and Cache

If the DB commits while updating the cache fails, readers may observe stale data. Define invalidation strategies, TTLs, versioning, and stale-read handling. Never treat cache operations as part of a DB ACID transaction. For data requiring high consistency like balances or authorization, consider the authoritative data source and suitable read rules.

## 12. Ordering, Concurrency, and Event Versioning Issues

At-least-once delivery does not only produce duplicate events; distributed systems can also receive events out of order. For example:

~~~text
OrderConfirmed(orderId=O, version=3)
OrderCancelled(orderId=O, version=4)
~~~

If a consumer processes version=4 first and a copy of version=3 arrives later and overwrites status, the order could be wrongly "re-confirmed."

One or more safeguards are needed:

- Include aggregate_id and a monotonically increasing version number in events when business logic requires ordering.
- Validate state transitions; reject older messages trying to overwrite newer states.
- Configure partitioning/routing by aggregate key where supported by the broker, while still guarding against retries, replays, and concurrent processing.
- Use optimistic locking, row locks, or constraints when updating the same aggregate in the database.
- Record event_id to prevent duplicates and version to prevent out-of-order application: these solve **two different problems**.

Idempotency also has scope: IDs for a request, event, payment, or reservation are not the same thing. Place keys at the exact boundary where duplicate requests can arise.

## 13. Retries, Timeouts, and Recovery Without Amplifying Failures

Unlimited rapid retries can overload external systems. A safe policy usually includes:

| Mechanism | Purpose | Notes |
|---|---|---|
| Retry with backoff and jitter | Smooths bursts after transient failures | Preserve the idempotency key across all attempts |
| Deadlines/timeouts | Bounds wait time per step | Timeout does not prove the target system did not process it |
| Lease + reclaim | Recovers jobs after a worker crashes | Leases must expire and handle contention properly |
| Dead-letter / parking | Isolates persistently failing messages | Must have ways to inspect, fix, and replay under control |
| Reconciliation | Compares local state with external systems | Crucial for payments and events with lost acknowledgments |
| Circuit breaker / concurrency limits | Avoids piling failures onto a degraded service | Does not replace durable retries or reconciliation |
| Logs/traces/metrics | Shows which workflow is stuck | Never log sensitive data like tokens or card details |

Metrics to track include unpublished outbox event count, oldest record age, republish counts, consumer failures, time from commit to completion, count of PENDING/RECONCILING Sagas, and failed compensation steps.

Merely logging exceptions without persisting recovery state loses track of work on restart. Conversely, an outbox or durable workflow table must have an operational process ensuring those records actually resume processing.

## 14. Choosing Transaction Boundaries in Java

When designing a feature, answer each question clearly:

1. **What is the authoritative data source?** For example, the orders DB is authoritative for order status; Payment Service is authoritative for charges.
2. **Which changes must commit atomically right away?** For example, a PENDING order and an OrderCreated outbox entry in the same DB.
3. **Which steps can only complete later?** For example, inventory reservation, payment, email.
4. **If the process crashes at each point, how does it recover?** Durable records, identifiers, and workers/reconciliation are required.
5. **What if a message or request arrives twice?** UNIQUE constraints, idempotency keys, and state checks.
6. **What if steps arrive out of order or concurrently?** Versions, locks, state-machine validation.
7. **When can success be reported to the user?** Depends on the API contract: "order received," "order placed," and "paid" are distinct milestones.

An example of a clear boundary:

~~~text
HTTP POST /orders
   |
   v
Local DB TX:
  - INSERT orders(status=PENDING)
  - INSERT outbox_events(OrderCreated)
COMMIT
   |
   v
HTTP 202 Accepted + orderId
   |
   v
Dispatcher -> Broker -> Inventory/Payment
   |
   v
Order status updates to CONFIRMED/CANCELLED via local TX
   |
   v
GET /orders/{id} or event/webhook reports final state
~~~

HTTP 202 Accepted is an option **when the API has an asynchronous processing contract**; not every API needs to return 202. The core principle is never claiming "everything completed" when only one local step committed.

### 14.1. Specific Notes for Spring

- @Transactional uses proxies under typical configuration. Self-calls via this.someMethod() on the same object may bypass the proxy and fail to activate the expected transaction.
- Default rollback applies to RuntimeException and Error; for checked exceptions, configure rollbackFor or translate into suitable errors if rollback is desired.
- Transaction context does not automatically propagate across threads, @Async tasks, or external processes as a shared transaction.
- A method using multiple DataSources with only one transaction manager does not automatically cover both DataSources.
- Do not hold a DB transaction open while calling slow external APIs; use short transactions solely for local data changes.

Do not infer behavior from annotation names or repository method names; when needed, inspect the actual transaction manager, DataSource, propagation, and executed SQL of the application.

## 15. Case-Study Exercises

### Exercise 1. Publish Before Commit

A service has @Transactional, inserts into orders, and publishes OrderCreated. The broker acknowledges success, yet the DB commit fails.

**Question:** What might the consumer see? Does moving publish to afterCommit solve this completely?

**Suggested answer:** The consumer may receive an event for an order that does not exist in committed state. afterCommit avoids publishing before commit, yet still leaves a window where the DB commits and the process dies before publishing. A transactional outbox stores event intent with the order in the same DB transaction and dispatches afterward.

### Exercise 2. Payment Timeout

An application calls a payment gateway and times out. The client resends the HTTP request with a new request ID and the system charges again.

**Question:** What is the main risk and how should it be handled?

**Suggested answer:** A timeout does not prove the charge failed; retrying with a new request ID can charge twice. Keep the key stable, persist an UNKNOWN/RECONCILING state, query provider status or use authenticated webhooks, and finalize state only when sufficient evidence exists.

### Exercise 3. Outbox Published but Not Marked

The dispatcher publishes event E successfully and crashes before updating published_at. After restart, E is published again.

**Question:** Is the outbox broken? Where must control happen?

**Suggested answer:** This is expected behavior under at-least-once delivery. Consumers use event_id to prevent duplicate processing inside the same local transaction as business changes, while also using business keys to prevent unwanted duplicate effects.

### Exercise 4. Two Databases in One Service

A Spring service has two repositories, each using its own DataSource and transaction manager. The outer method has @Transactional.

**Question:** Can you assert that both databases commit atomically?

**Suggested answer:** No. Inspect the actual transaction manager and how resources are enlisted. Without XA/2PC or an equivalent mechanism, each DB commits independently; choose a recovery model such as Saga, outbox synchronization, or redesigning data boundaries.

### Exercise 5. Email Sent, Then Saga Compensated

An order was confirmed and an email was sent. Later a final step fails, causing the order to be canceled.

**Question:** Why can't this be called a full rollback?

**Suggested answer:** An email delivered to a recipient is not deleted when DB state changes. A correction email can be sent, yet that is an additional action, not an exact restoration of the world prior to sending. Choose email timing and content according to actual business state.

## 16. Design and Failure-Testing Checklist

- [ ] Clearly define local transaction scope: connection, DataSource, database, transaction manager.
- [ ] List all non-DB side effects: HTTP, brokers, storage, email, cache, other databases.
- [ ] Map failure windows before/after every commit, publish, ACK, and HTTP response.
- [ ] Persist intent durably when an external step must happen after DB commit.
- [ ] Use idempotency keys, constraints, and version checks to handle retries, duplicates, and out-of-order delivery.
- [ ] Never treat exceptions/timeouts as definitive proof that an external system did not execute the task.
- [ ] Define PENDING/UNKNOWN states and reconciliation paths to final states.
- [ ] Design compensation, retries, limits, and manual handling for steps that cannot roll back.
- [ ] Monitor outbox backlog, event age, retries, stuck Sagas, and cross-system data drift.
- [ ] Test crash scenarios after DB commit, after broker ACK, before marking published, after consumer commit, and before returning responses.
- [ ] Evaluate XA costs/limits before adopting it, and only when resources genuinely support distributed transactions.
- [ ] Ensure APIs report the accurate level of business completion: "accepted" differs from "paid and shipped."

**Takeaway:** local transactions are the foundation protecting consistency **inside one persistence boundary**. When a Java workflow crosses that boundary, you cannot rely on one commit or @Transactional to make all systems change atomically together. Reliable designs coordinate **durable state, outboxes, idempotency, retries, reconciliation, and compensating actions** tailored to business requirements.
