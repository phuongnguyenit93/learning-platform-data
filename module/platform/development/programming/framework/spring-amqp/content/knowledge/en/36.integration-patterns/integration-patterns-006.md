# Sagas and Business Orchestration Boundaries via Messaging

## 1. Why Do We Need a Saga When We Already Have RabbitMQ and Spring AMQP?

In the **Integration Patterns** chapter of the **SPRING_AMQP** module, we use `RabbitTemplate` to publish messages, `@RabbitListener` to consume them, and RabbitMQ exchanges–queues–bindings to route them. Publisher confirms, consumer acknowledgments, retries, dead-lettering, and observability make the transport **more reliable**, yet they **do not** turn multiple service databases into a single ACID transaction.

Consider an order creation workflow:

1. **Order Service** creates an order in `PENDING` state.
2. **Inventory Service** reserves stock.
3. **Payment Service** authorizes payment.
4. Order Service transitions the order to `CONFIRMED`.

If inventory reservation succeeds but payment is declined, we must **release the reserved stock**. If payment was already authorized and the system decides to cancel the order, we must **void the authorization** or **refund** if already captured. If a reply message is lost, the true payment status may be **unknown**: we must not blindly assume payment failed and auto-compensate.

A **Saga** is a pattern for coordinating a sequence of **local transactions** across multiple services via messages or APIs. Each service commits its own data independently; if a business step cannot complete, the Saga executes one or more **compensating actions** to bring the system to an **acceptable business state**. Compensation is not a physical rollback of previously committed transactions.

> **Core rule:** RabbitMQ transports **intent and outcomes**; the Saga manages **progress, timeouts, and continue-or-compensate decisions**; each service owns **its own database and business invariants**.

This lesson covers both **choreography** and **orchestration**, focusing on orchestration boundaries; command/event contracts, saga state machines, outbox/inbox, idempotency, compensation, retries/DLQs, deadlines, observability, and testing with Spring AMQP.

## 2. How Does a Saga Differ from Transactions, Workflows, and Request–Reply?

| Concept | Boundary | Main guarantee | What never to assume |
| --- | --- | --- | --- |
| **Local DB transaction** | Single database/transaction manager | ACID across tables in that transaction | Atomic commit across RabbitMQ + another DB |
| **AMQP publisher confirms** | Producer → broker | Broker confirmed the publish per confirm semantics | Consumer finished business processing |
| **Consumer ACK** | Consumer → broker | Delivery acknowledged by consumer | Every service in the workflow committed |
| **Request–reply** | One request, one reply | Request/response correlation within one interaction | Multiple business steps committed atomically |
| **Saga** | Multiple local transactions and compensating steps | Drives progress to a policy-defined final outcome | Exactly-once delivery, system-wide physical rollback |
| **2-phase commit/XA** | Shared transaction manager across XA-capable resources | Atomic commit via 2PC protocol when properly supported | Spring AMQP `RabbitTransactionManager` provides XA for DB + RabbitMQ |

In Spring AMQP, `channelTransacted` and external transaction synchronization implement **Best Efforts 1 Phase Commit**, which does not guarantee strict atomicity across RabbitMQ and a database. `RabbitTransactionManager` does not provide XA transactions for JDBC. <https://docs.spring.io/spring-amqp/reference/amqp/transactions.html>

Therefore, do not write:

```java
@Transactional
public void createOrder(CreateOrderRequest request) {
    orderRepository.save(...);
    rabbitTemplate.convertAndSend("saga.commands.x", "inventory.reserve", ...);
    // Publishing here does not make RabbitMQ and the DB commit atomically.
}
```

If the DB rolls back after publishing, another consumer still receives the command; if the DB commits and the JVM crashes before publishing, the command is never sent. **Transactional outbox** bridges this gap by **persisting state + publishing intent** in the same DB transaction; a relay sends afterward and may send duplicates, so consumers must be idempotent.

## 3. Choreography or Orchestration?

Two common styles for coordinating a Saga:

### 3.1. Choreography: Services React to Domain Events

```mermaid
sequenceDiagram
    participant O as Order Service
    participant B as RabbitMQ
    participant I as Inventory Service
    participant P as Payment Service
    O->>B: OrderCreated
    B->>I: OrderCreated
    I->>I: Reserve inventory (local TX)
    I->>B: InventoryReserved
    B->>P: InventoryReserved
    P->>P: Authorize payment (local TX)
    P->>B: PaymentAuthorized / PaymentDeclined
    B->>O: Payment outcome
    O->>O: Confirm or cancel order
```

No central service issues every command. Each participant subscribes to relevant **domain events** and may emit new events.

**Pros:** no central coordinator, coupled only to event contracts; works well for short flows with few branches. **Trade-offs:** progress logic is scattered across services, making it hard to see who owns timeouts, compensation branches, and completion conditions; easy to create event cycles or hidden dependencies.

For example, when `PaymentDeclined` occurs, who emits `ReleaseInventory`? If Inventory Service must "know" Order-specific business rules, choreography gradually morphs into distributed orchestration without an explicit state machine.

### 3.2. Orchestration: One Coordinator Owns State and Decisions

```mermaid
sequenceDiagram
    participant O as Order API
    participant S as Saga Orchestrator
    participant B as RabbitMQ
    participant I as Inventory Service
    participant P as Payment Service
    O->>S: Start OrderSaga
    S->>B: ReserveInventory command
    B->>I: ReserveInventory
    I->>B: InventoryReserved / InventoryRejected
    B->>S: Inventory outcome
    S->>B: AuthorizePayment command
    B->>P: AuthorizePayment
    P->>B: PaymentAuthorized / PaymentDeclined
    B->>S: Payment outcome
    alt Payment authorized
      S->>O: Confirm order
    else Payment declined
      S->>B: ReleaseInventory command
      B->>I: ReleaseInventory
      I->>B: InventoryReleased
      B->>S: InventoryReleased
      S->>O: Cancel order
    end
```

The coordinator (**orchestrator**) stores `sagaId`, `state`, version, deadlines, issued commands, and applied replies. It decides the **next step**, while **never** writing directly to Inventory's or Payment's databases.

**Pros:** progress policies, timeouts, compensations, and investigation state live in one place; fits long, multi-branch flows. **Trade-offs:** requires building a persistent state machine, scaling out, deduplicating, reliably emitting commands, and avoiding turning the orchestrator into a "god service" holding every participant's internal business logic.

### 3.3. Decision Table

| Question | Leans toward choreography | Leans toward orchestration |
| --- | --- | --- |
| Few steps, few branches | Yes | Possible, though often overkill |
| Many failure branches, timeouts, compensations | Harder to observe | Usually a better fit |
| Need an API to query `sagaId` progress | Must aggregate from multiple places | Central state already exists |
| Services jointly own a business flow | Works with clear event contracts | Can couple orchestrator to many teams |
| Many services/versions evolving independently | Requires strict event contract governance | Requires strict command/reply contract governance |
| Needs late-event handling and reconciliation | Needs distributed policies | Easy to model `UNKNOWN`/`RECONCILING` states |
| Demands strict ACID-like synchronous atomicity | Does not satisfy | Also does not satisfy |

**This hands-on lesson chooses orchestration** to make *coordination boundaries* explicit. Outbox, idempotency, compensation, and timeout principles apply equally to choreography.

## 4. Responsibility Boundaries: Who Owns What?

| Component | Owns | Must never do |
| --- | --- | --- |
| **Order Service / Orchestrator** | Order status, Saga state, transition policy, correlation, deadlines, command outbox, reply inbox | Directly update another service's stock/payment tables |
| **Inventory Service** | Stock, reservations, idempotent command handling, reply outbox | Decide payment capture/void itself |
| **Payment Service** | Authorization/capture/refund, external payment ID mapping, gateway idempotency | Directly update the Order DB |
| **RabbitMQ** | Exchanges/queues/bindings, delivery/confirm/ACK, configured retry/DLX | Hold Saga state in a transaction shared with DBs |
| **Operator / Support** | Exception handling, reconciliation, controlled replay | Infinite requeue or "force SUCCESS" when actual state is unknown |

**"The coordinator decides" does not mean the coordinator executes participants' local transactions.** For example, `ReserveInventory` carries `reservationId`, `sku`, and `quantity`; Inventory Service checks available stock, enforces locks/unique constraints, commits, and emits the **committed outcome**. The coordinator picks the next step based on that outcome.

A weak design has the coordinator invoke two repositories across two databases, hold a transaction open waiting on RabbitMQ, and assume `@Transactional` covers everything. A strong design keeps **transaction boundaries explicit in code and verified independently**.

## 5. Sample Business Workflow: Order → Reserve Inventory → Payment

### 5.1. Happy Path

1. API receives `PlaceOrder` with an **idempotency key**; creates Order `PENDING` + Saga `WAIT_INVENTORY` + command outbox `ReserveInventory` in **one DB transaction**.
2. Outbox relay publishes the command and waits for publisher confirm/return; messages may be republished with **the same `commandId`**.
3. Inventory handles the command **idempotently**, reserves stock in a DB transaction, and writes reply outbox `InventoryReserved`.
4. Orchestrator receives the reply, deduplicates via inbox, transitions `WAIT_INVENTORY → WAIT_PAYMENT`, and writes `AuthorizePayment` to the outbox in the same transaction.
5. Payment authorizes once per `paymentOperationId` at the gateway, persists the result durably, and emits `PaymentAuthorized`.
6. Orchestrator transitions Order `PENDING → CONFIRMED` and Saga `COMPLETED`.

### 5.2. Business Failure

If Inventory returns `InventoryRejected` (out of stock), the Saga transitions to `REJECTED` and Order to `CANCELLED`; **no release is needed** because no stock was reserved.

If Inventory reserved stock yet Payment returns an **explicit** `PaymentDeclined`:

1. Orchestrator transitions `WAIT_PAYMENT → WAIT_RELEASE` and emits `ReleaseInventory`.
2. Inventory releases the reservation and writes `InventoryReleased`.
3. Orchestrator transitions to `CANCELLED`; Order is marked cancelled.

**Only an "explicit payment decline" allows immediate release in this example.** If Payment Service times out, the gateway might have authorized while the reply was lost. In that case the Saga must transition to **`PAYMENT_UNKNOWN` or `RECONCILING_PAYMENT`**, querying the result by idempotency key / provider transaction ID. If reconciliation shows the payment was authorized and must be cancelled, you must **void the authorization before releasing**; if already captured, run a policy-driven refund flow.

### 5.3. Core States and Transitions

| Current state | Event / condition | New state | Action inside Orchestrator's local TX |
| --- | --- | --- | --- |
| `NEW` | Start accepted | `WAIT_INVENTORY` | Save Order `PENDING` + Saga + outbox `ReserveInventory` |
| `WAIT_INVENTORY` | `InventoryReserved` | `WAIT_PAYMENT` | Save reservation ID + outbox `AuthorizePayment` |
| `WAIT_INVENTORY` | `InventoryRejected` | `REJECTED` | Order `CANCELLED`, record reason |
| `WAIT_PAYMENT` | `PaymentAuthorized` | `COMPLETED` | Order `CONFIRMED`, save authorization ID |
| `WAIT_PAYMENT` | Definite `PaymentDeclined` | `WAIT_RELEASE` | Outbox `ReleaseInventory` |
| `WAIT_PAYMENT` | Unknown timeout | `PAYMENT_UNKNOWN` | Outbox `QueryPaymentStatus` / reconciliation scheduler |
| `PAYMENT_UNKNOWN` | Verified authorized, proceed with fulfillment | `COMPLETED` | Order `CONFIRMED` per policy |
| `PAYMENT_UNKNOWN` | Verified authorized, must cancel | `WAIT_VOID` | Outbox `VoidPayment` |
| `WAIT_VOID` | `PaymentVoided` | `WAIT_RELEASE` | Outbox `ReleaseInventory` |
| `WAIT_RELEASE` | `InventoryReleased` | `CANCELLED` | Order `CANCELLED` |
| Any compensating state | Unrecoverable failure past threshold | `MANUAL_REVIEW` | Record manual task and audit entry |

Real implementations may need more states (partial reservations, payment capture, shipping, refunds). The table above is a **minimal state machine** preserving critical reconciliation branches; avoid inventing meaningless extra steps.

**Distinguish Saga state from Order state:** `WAIT_RELEASE` is an orchestration state; Order can display "Cancelling" until compensation finishes. Never return `CANCELLED` as a final state while inventory reservations remain unreleased.

## 6. Standardizing Message Contracts: Commands, Events, and Correlation

### 6.1. Essential Properties

Example command:

```json
{
  "messageId": "efb98ae2-a74a-4d3b-b782-7867249fc52b",
  "sagaId": "2d291eef-8e0a-4577-aee7-0d8f1a66b58c",
  "orderId": "ORD-2026-1007",
  "commandId": "efb98ae2-a74a-4d3b-b782-7867249fc52b",
  "kind": "ReserveInventory",
  "schemaVersion": 1,
  "reservationId": "RES-ORD-2026-1007",
  "sku": "SKU-100",
  "quantity": 2,
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

Reply:

```json
{
  "eventId": "4a635fd3-b771-4488-a0b8-0c8c2b2ba828",
  "sagaId": "2d291eef-8e0a-4577-aee7-0d8f1a66b58c",
  "commandId": "efb98ae2-a74a-4d3b-b782-7867249fc52b",
  "orderId": "ORD-2026-1007",
  "kind": "InventoryReserved",
  "schemaVersion": 1,
  "reservationId": "RES-ORD-2026-1007",
  "occurredAt": "2026-11-26T03:00:02Z"
}
```

Different IDs serve different purposes:

| Field | Meaning | Must remain stable across retries? |
| --- | --- | --- |
| `sagaId` | Correlates the entire workflow | **Yes** |
| `orderId` | Business key served by the Saga | **Yes** |
| `commandId` | Identifies **one logical command**; publisher relay may resend | **Yes**, for the same command |
| `eventId` | Identifies **one logical reply/event** stored in participant's outbox | **Yes**, when relay retries reply |
| `reservationId` | Idempotency key at Inventory | **Yes**, across all retries/resumes |
| `paymentOperationId` | Idempotency key at Payment/gateway | **Yes** |
| `schemaVersion` | Contract version for conversion/validation | Must not change arbitrarily within the same event |
| `attemptNo` | Transport attempt counter (optional) | May change; **not** a primary dedup key |

**Never mint a new `commandId` whenever a relay hits a confirm timeout.** If the Saga intentionally issues a **genuinely new step** after reconciliation, that new step gets its own `commandId`. Never use timestamps or RabbitMQ delivery tags as stable business identifiers.

### 6.2. Command vs. Event

- A **Command** requests a specific action with a **named target**: `ReserveInventory` → Inventory Service; `AuthorizePayment` → Payment Service.
- An **Event** states a fact that occurred or a step result: `InventoryReserved`, `PaymentDeclined`; typically emitted by a participant **after local DB commit**.
- A **Reply** in orchestration can be an event carrying `commandId` to link back to the processed command.
- A **Compensation command** is a distinct business command, not reversing RabbitMQ ACK/NACK order; for example, `ReleaseInventory` must work even if the earlier step committed long ago.

When using AMQP headers like `correlationId` or `type`, keep **critical IDs/contracts in the durable payload** and avoid relying on Java `__TypeId__` type headers from untrusted publishers. Consumers should deserialize into a queue-specific known DTO and validate `schemaVersion` and `kind` against an allowlist.

### 6.3. Java DTOs Matching a Simple Wire Contract

Example using Java 17+ and JSON via Jackson 2 (Spring Boot 3.x / Spring AMQP 3.x):

```java
import java.time.Instant;
import java.util.UUID;

public record SagaCommand(
        UUID commandId,
        UUID sagaId,
        String orderId,
        String kind,
        int schemaVersion,
        String resourceId,
        String sku,
        int quantity,
        Instant occurredAt
) {}

public record SagaReply(
        UUID eventId,
        UUID sagaId,
        UUID commandId,
        String orderId,
        String kind,
        int schemaVersion,
        String resourceId,
        String reason,
        Instant occurredAt
) {}
```

In large systems, **dedicated DTOs per command/event** are more type-safe than a generic DTO with many nullable fields. These record shapes keep focus on correlation, idempotency, and the state machine; production code must validate `kind` and required-field combinations for each command.

## 7. Designing RabbitMQ Topology for a Saga

### 7.1. One Exchange for Commands and One Exchange for Replies/Events

```mermaid
flowchart LR
    S["Saga Orchestrator<br/>Outbox Relay"] --> CX["saga.commands.x<br/>direct exchange"]
    CX -->|inventory.reserve / inventory.release| IQ["inventory.commands.q"]
    CX -->|payment.authorize / payment.void| PQ["payment.commands.q"]
    IQ --> I["Inventory Service"]
    PQ --> P["Payment Service"]
    I --> RX["saga.replies.x<br/>direct exchange"]
    P --> RX
    RX -->|inventory.* / payment.*| SQ["saga.replies.q"]
    SQ --> O["Saga reply consumer<br/>state machine + inbox"]
```

In orchestration with **one logical Saga coordinator deployed across multiple replicas**, those replicas compete on **a single `saga.replies.q` queue**. Do not create one queue per Saga: Saga state lives in the DB, so any replica can handle any reply for `sagaId` with proper locking/transactions.

If multiple independent consumer groups need the outcomes, bind **separate queues** to the events exchange. Never let an Analytics consumer and the Saga coordinator compete on the same queue if both must receive every reply.

### 7.2. Configuring Topology with Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SagaRabbitTopology {

    @Bean DirectExchange sagaCommandsExchange() {
        return new DirectExchange("saga.commands.x", true, false);
    }

    @Bean DirectExchange sagaRepliesExchange() {
        return new DirectExchange("saga.replies.x", true, false);
    }

    @Bean DirectExchange sagaDlx() {
        return new DirectExchange("saga.dlx", true, false);
    }

    @Bean Queue inventoryCommandsQueue() {
        return QueueBuilder.durable("inventory.commands.q")
                .deadLetterExchange("saga.dlx")
                .deadLetterRoutingKey("inventory.invalid")
                .build();
    }

    @Bean Queue paymentCommandsQueue() {
        return QueueBuilder.durable("payment.commands.q")
                .deadLetterExchange("saga.dlx")
                .deadLetterRoutingKey("payment.invalid")
                .build();
    }

    @Bean Queue sagaRepliesQueue() {
        return QueueBuilder.durable("saga.replies.q")
                .deadLetterExchange("saga.dlx")
                .deadLetterRoutingKey("reply.invalid")
                .build();
    }

    @Bean Queue sagaDlq() {
        return QueueBuilder.durable("saga.invalid.dlq").build();
    }

    @Bean Binding reserveRoute(Queue inventoryCommandsQueue,
                               DirectExchange sagaCommandsExchange) {
        return BindingBuilder.bind(inventoryCommandsQueue)
                .to(sagaCommandsExchange).with("inventory.reserve");
    }

    @Bean Binding releaseRoute(Queue inventoryCommandsQueue,
                               DirectExchange sagaCommandsExchange) {
        return BindingBuilder.bind(inventoryCommandsQueue)
                .to(sagaCommandsExchange).with("inventory.release");
    }

    @Bean Binding authorizeRoute(Queue paymentCommandsQueue,
                                 DirectExchange sagaCommandsExchange) {
        return BindingBuilder.bind(paymentCommandsQueue)
                .to(sagaCommandsExchange).with("payment.authorize");
    }

    @Bean Binding voidRoute(Queue paymentCommandsQueue,
                            DirectExchange sagaCommandsExchange) {
        return BindingBuilder.bind(paymentCommandsQueue)
                .to(sagaCommandsExchange).with("payment.void");
    }

    @Bean Binding inventoryReplyRoute(Queue sagaRepliesQueue,
                                     DirectExchange sagaRepliesExchange) {
        return BindingBuilder.bind(sagaRepliesQueue)
                .to(sagaRepliesExchange).with("inventory.result");
    }

    @Bean Binding paymentReplyRoute(Queue sagaRepliesQueue,
                                   DirectExchange sagaRepliesExchange) {
        return BindingBuilder.bind(sagaRepliesQueue)
                .to(sagaRepliesExchange).with("payment.result");
    }

    @Bean Binding inventoryInvalidRoute(Queue sagaDlq,
                                        DirectExchange sagaDlx) {
        return BindingBuilder.bind(sagaDlq)
                .to(sagaDlx).with("inventory.invalid");
    }

    @Bean Binding paymentInvalidRoute(Queue sagaDlq,
                                      DirectExchange sagaDlx) {
        return BindingBuilder.bind(sagaDlq)
                .to(sagaDlx).with("payment.invalid");
    }

    @Bean Binding replyInvalidRoute(Queue sagaDlq,
                                    DirectExchange sagaDlx) {
        return BindingBuilder.bind(sagaDlq)
                .to(sagaDlx).with("reply.invalid");
    }
}
```

Notes:

- The example declares **default durable classic queues** to keep focus on the Saga. Systems needing broker node fault tolerance should consider **quorum queues** and cluster/replication configuration—never confuse `durable` with replication.
- `RabbitAdmin` can declare these beans when the AMQP connection opens; when services deploy independently, establish a **clear topology owner** (IaC/definitions/deploy job) rather than giving every service admin rights to declare everything.
- Dead-lettering requires **DLX + DLQ + bindings**. Never auto-requeue forever on unfixable data errors.
- With direct exchanges, replies use routing key `inventory.result` or `payment.result`; `kind` inside the JSON distinguishes the exact outcome. `sagaId` identifies which Saga instance to update—it must **never** become a per-Saga queue name.

## 8. Persisting Saga State and Outbox/Inbox in the Database

### 8.1. Illustrative PostgreSQL Schema on the Orchestrator Side

```sql
CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'CONFIRMED',
                         'CANCELLING', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE saga_instance (
    saga_id UUID PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE REFERENCES orders(order_id),
    state TEXT NOT NULL,
    state_version BIGINT NOT NULL DEFAULT 0,
    reservation_id TEXT,
    authorization_id TEXT,
    deadline_at TIMESTAMPTZ,
    failure_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE saga_inbox (
    event_id UUID PRIMARY KEY,
    saga_id UUID NOT NULL,
    command_id UUID NOT NULL,
    payload JSONB NOT NULL,
    handling_state TEXT NOT NULL
        CHECK (handling_state IN ('RECEIVED','APPLIED','DEFERRED','IGNORED')),
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    applied_at TIMESTAMPTZ
);

CREATE TABLE saga_outbox (
    message_id UUID PRIMARY KEY,
    saga_id UUID NOT NULL,
    command_id UUID NOT NULL,
    exchange_name TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'NEW'
        CHECK (status IN ('NEW','IN_FLIGHT','SENT')),
    attempts INT NOT NULL DEFAULT 0,
    claim_token UUID,
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);

CREATE INDEX ix_saga_outbox_pending
    ON saga_outbox (status, lease_until, created_at);

CREATE INDEX ix_saga_inbox_deferred
    ON saga_inbox (saga_id, received_at)
    WHERE handling_state = 'DEFERRED';
```

**Invariants:**

- Unique `saga_instance.order_id`: the same Order cannot accidentally spawn two Saga instances for one business command.
- Stable `saga_outbox.message_id`: the outbox relay retries **the exact same logical message**, never generating a new ID.
- Unique `saga_inbox.event_id`: replies redelivered by the broker or resent by a participant relay **never apply a state transition twice**.
- `state_version` provides optimistic locking/auditing and helps guard against concurrent worker overwrites.
- `DEFERRED` retains early/out-of-order replies for reprocessing; **never** mark them done and silently drop them.

If sharing one physical PostgreSQL server in a demo, **separate schemas, connections, and ownership** for Inventory/Payment/Orchestrator; in production never grant the Orchestrator direct access to other services' tables.

### 8.2. Command Outbox and Saga State Must Commit Together

Starting a Saga must persist changes in **one local database transaction**:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StartSagaService {
    private final JdbcTemplate jdbc;
    private final SagaOutboxWriter outbox;

    StartSagaService(JdbcTemplate jdbc, SagaOutboxWriter outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public UUID start(String orderId, String sku, int quantity) {
        UUID sagaId = UUID.randomUUID();

        // Unique order_id guards against two requests for the same order.
        jdbc.update("""
            INSERT INTO orders(order_id, status)
            VALUES (?, 'PENDING')
            """, orderId);

        jdbc.update("""
            INSERT INTO saga_instance
              (saga_id, order_id, state, deadline_at)
            VALUES (?, ?, 'WAIT_INVENTORY', now() + interval '2 minutes')
            """, sagaId, orderId);

        UUID commandId = UUID.randomUUID();
        var command = new SagaCommand(
                commandId, sagaId, orderId, "ReserveInventory", 1,
                "RES-" + orderId, sku, quantity,
                java.time.Instant.now());

        outbox.append(
                sagaId, commandId,
                "saga.commands.x", "inventory.reserve",
                command);
        return sagaId;
    }
}
```

`SagaOutboxWriter.append(...)` is an application-implemented repository: **it inserts a row into `saga_outbox` using the exact same `JdbcTemplate`/DataSource/transaction**, serializing the command to JSON and storing `commandId` as `message_id`. This is an **intentional extension point**; the snippet above does not compile standalone without that repository.

**Why not call `RabbitTemplate` inside this method?** Because if the DB transaction rolls back after RabbitMQ accepted the command, Inventory could reserve stock for a non-existent order. The outbox guarantees **the command can only be published once the Saga transaction commits**. If commit succeeds and the relay crashes, the row stays in the DB for another attempt.

In a real API, `start` needs idempotency per request/order key; for instance, a unique key rejects duplicates. Handle duplicates by querying the existing Saga and verifying payload fingerprints rather than creating a second Saga.

## 9. Outbox Relay Using RabbitTemplate and Publisher Confirms

### 9.1. Spring Boot Configuration

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-1.internal:5672,rabbit-2.internal:5672"
    username: "saga_app"
    password: ${RABBITMQ_PASSWORD}
    virtual-host: "/orders"
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 2
```

**Explanation:** publisher confirms confirm the broker accepted the publish; mandatory returns detect messages **not routed to any queue**. If a confirm ACKs yet the message was returned, never treat the command as having reached its destination.

### 9.2. Relay Algorithm Respecting Transaction Boundaries

```text
BEGIN DB TX:
  claim 1 outbox row NEW or expired-lease IN_FLIGHT
  SELECT ... FOR UPDATE SKIP LOCKED
  set claim_token, lease_until, attempts
COMMIT

publish message to exchange/routing-key
  messageProperties.messageId = outbox.message_id (stable)
  correlationData ID = message_id + claim_token (attempt identity)
wait confirm (bounded timeout)
  if ACK && no returned:
      BEGIN DB TX:
          UPDATE outbox SET status=SENT
          WHERE message_id=? AND claim_token=?
      COMMIT
  else:
      leave retryable / backoff
```

Never hold a DB transaction and row lock while waiting for RabbitMQ publisher confirms. With multiple relay pods, leases and claim tokens stop two workers from claiming the same row simultaneously, though they **do not completely eliminate duplicate publishes** when leases expire or confirm outcomes are lost.

### 9.3. Illustrative Publish Helper

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class SagaCommandPublisher {
    private final RabbitTemplate template;

    SagaCommandPublisher(RabbitTemplate template) {
        this.template = template;
    }

    boolean publishAndConfirm(UUID messageId,
                              String exchange,
                              String routingKey,
                              String json,
                              UUID claimToken) throws Exception {
        var properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setMessageId(messageId.toString());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        var message = new Message(
                json.getBytes(StandardCharsets.UTF_8), properties);

        var correlation = new CorrelationData(
                messageId + ":" + claimToken);

        template.send(exchange, routingKey, message, correlation);

        var confirm = correlation.getFuture().get(10, TimeUnit.SECONDS);
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

**This is only the publish/confirm-check helper for the relay**, excluding DB claim/mark, timeout policy, and scheduling—those belong in separate transactions. On timeout, exception, or return, the relay leaves the row retryable; if the broker accepted it but the confirm was lost, the command is republished with the same `messageId`/`commandId`.

**Never equate publisher confirms with participant success**: they confirm RabbitMQ receipt, not that Inventory reserved stock or Payment authorized funds.

## 10. Participants: Command Handlers Must Be Idempotent and Use a Reply Outbox

### 10.1. Inventory Service Local Schema

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INT NOT NULL CHECK (available >= 0)
);

CREATE TABLE inventory_reservation (
    reservation_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    state TEXT NOT NULL CHECK (state IN ('RESERVED','RELEASED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inventory_command_inbox (
    command_id UUID PRIMARY KEY,
    reservation_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inventory_reply_outbox (
    event_id UUID PRIMARY KEY,
    command_id UUID NOT NULL,
    saga_id UUID NOT NULL,
    reply_payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'NEW',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Inventory requires two levels of idempotency:

- **Message/command dedup:** unique `command_id` prevents handling the exact same command twice on redelivery.
- **Business dedup:** unique `reservation_id` prevents two commands with different IDs for the same logical reservation from deducting stock twice.

Never rely solely on the command's `command_id` if an orchestrator bug or timeout might issue a new Reserve command with a different ID for the same reservation. The business key is an independent safeguard.

### 10.2. Reserve Logic Inside One Transaction

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryCommandService {
    private final JdbcTemplate jdbc;
    private final InventoryReplyWriter replies;

    InventoryCommandService(JdbcTemplate jdbc, InventoryReplyWriter replies) {
        this.jdbc = jdbc;
        this.replies = replies;
    }

    @Transactional
    public void reserve(SagaCommand command) {
        // If commandId was already processed: do not modify stock.
        int isNewCommand = jdbc.update("""
            INSERT INTO inventory_command_inbox
              (command_id, reservation_id)
            VALUES (?, ?)
            ON CONFLICT (command_id) DO NOTHING
            """, command.commandId(), command.resourceId());

        if (isNewCommand == 0) {
            return;
        }

        // Business idempotency boundary:
        // reservationId is the one-time stock-reservation key.
        String existingState = jdbc.query("""
            SELECT state FROM inventory_reservation
            WHERE reservation_id = ?
            """, rs -> rs.next() ? rs.getString("state") : null,
            command.resourceId());

        if (existingState != null) {
            // Records sharing the same ID must also cross-check sagaId/SKU/quantity.
            // Never report RESERVED if the reservation is already RELEASED.
            if ("RESERVED".equals(existingState)) {
                replies.recordResult(command, "InventoryReserved", null);
            }
            else {
                replies.recordResult(command, "InventoryRejected",
                        "RESERVATION_ALREADY_RELEASED");
            }
            return;
        }

        int changed = jdbc.update("""
            UPDATE stock SET available = available - ?
            WHERE sku = ? AND available >= ?
            """,
            command.quantity(), command.sku(), command.quantity());

        if (changed == 0) {
            replies.recordResult(command, "InventoryRejected",
                    "INSUFFICIENT_STOCK");
            return;
        }

        jdbc.update("""
            INSERT INTO inventory_reservation
              (reservation_id, saga_id, order_id,
               sku, quantity, state)
            VALUES (?, ?, ?, ?, ?, 'RESERVED')
            """,
            command.resourceId(), command.sagaId(),
            command.orderId(), command.sku(), command.quantity());

        replies.recordResult(command, "InventoryReserved", null);
    }
}
```

`InventoryReplyWriter.recordResult(...)` is a local repository: it creates a `SagaReply` with a fresh `eventId` **once** and inserts it into `inventory_reply_outbox` **inside Inventory's own DB transaction**. A separate relay sends to `saga.replies.x` with routing key `inventory.result`. A bean implementing this method must exist; the snippet shows **transaction boundaries**, not a standalone full build.

**Concurrency note:** checking `existingState` on reservation **is not a sufficient guard alone** if two distinct `commandId`s for the same `reservationId` run concurrently. The unique constraint `inventory_reservation.reservation_id` must act as the final barrier; production code should add one of these safeguards:

- Lock on `reservation_id` with an advisory lock or aggregate lock inside the transaction; or
- Claim the business operation in a unique table **before** deducting stock, then proceed under row locks; or
- Handle `unique_violation` by rolling back the losing transaction, reading the committed reservation in a fresh transaction, and emitting a consistent reply.

**Never** catch `DataIntegrityViolationException` and keep executing inside an aborted PostgreSQL transaction. Roll back and handle the duplicate in a new transaction without losing the reply. In follow-on exercises, you can introduce a `reservation_operation` table to claim the unique key before `UPDATE stock`.

### 10.3. ReleaseInventory Is a Compensation Operation

Unlike reserve, release must be idempotent on an **existing reservation**:

```text
BEGIN Inventory DB transaction
  lookup reservation by reservationId FOR UPDATE
  if state = RELEASED:
      append/reuse InventoryReleased reply; DO NOT add stock again
  else if state = RESERVED:
      UPDATE reservation SET state = RELEASED
      UPDATE stock SET available = available + reserved quantity
      append InventoryReleased reply outbox
  else:
      return controlled "not-found/unknown" outcome for reconciliation
COMMIT
```

Never trust `sku`/`quantity` from a new `ReleaseInventory` command without checking the persisted reservation; a wrong quantity could over-credit stock. The restored quantity must come from the **committed reservation record**.

If a release arrives before reserve due to message reordering, do not "ACK and forget" when stock still needs releasing later. Store a **tombstone/cancellation intent** keyed by `reservationId`: a subsequent reserve sees the cancellation intent and skips reserving, or reserves and immediately releases per state machine. This illustrates **why business-key ordering matters**.

## 11. @RabbitListener: ACK Only After the Local Transaction Commits

Participants receive commands via `@RabbitListener`; to avoid trusting Java class names attached via `__TypeId__` by a publisher, the example accepts raw `Message` and parses into a fixed DTO:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryCommandListener {
    private final ObjectMapper json;
    private final InventoryCommandService service;
    private final InventoryReleaseService releaseService;

    InventoryCommandListener(
            ObjectMapper json,
            InventoryCommandService service,
            InventoryReleaseService releaseService) {
        this.json = json;
        this.service = service;
        this.releaseService = releaseService;
    }

    @RabbitListener(
            id = "inventoryCommands",
            queues = "inventory.commands.q")
    public void onCommand(Message message) {
        final SagaCommand cmd;
        try {
            cmd = json.readValue(message.getBody(), SagaCommand.class);
        }
        catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Malformed saga command", ex);
        }

        if (cmd == null || cmd.commandId() == null
                || cmd.sagaId() == null
                || cmd.resourceId() == null
                || cmd.schemaVersion() != 1) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid saga command contract");
        }

        switch (cmd.kind()) {
            case "ReserveInventory" -> service.reserve(cmd);
            case "ReleaseInventory" -> releaseService.release(cmd);
            default -> throw new AmqpRejectAndDontRequeueException(
                    "Unsupported inventory command kind");
        }
        // AUTO ack: Spring container ACKs after successful method return.
    }
}
```

`InventoryReleaseService` is an independent compensation service that must also use a local transaction and reply outbox per section 10.3. The listener **must never** call `RabbitTemplate.convertAndSend(...)` to emit replies **before DB commit**; use an outbox just like reserve.

**Why ACK after commit?** With a synchronous listener and Spring's `AcknowledgeMode.AUTO`, the service transaction completes before the listener returns. If the DB commits and the RabbitMQ connection drops before ACK, the broker may redeliver the command. `inventory_command_inbox` plus business-key idempotency prevents deducting stock twice. Conversely, if the DB rolls back and the exception propagates, the message retries per policy.

**Avoid infinite requeues:** unfixable JSON/contract errors use reject-without-requeue and DLQs; transient DB/API failures use bounded retries with backoff. Spring's `AUTO` is not RabbitMQ auto-ack.

## 12. Saga Orchestrator Handles Replies Atomically

### 12.1. Never Emit the Next Command Inside the Callback Before Commit

An anti-pattern:

```java
@RabbitListener(queues = "saga.replies.q")
void onInventoryReserved(SagaReply reply) {
    rabbitTemplate.convertAndSend(
        "saga.commands.x", "payment.authorize", newCommand);
    sagaRepository.updateState(reply.sagaId(), "WAIT_PAYMENT");
}
```

If publishing succeeds and the DB state update fails, Payment may authorize for a Saga still stuck in `WAIT_INVENTORY`. If the DB updates first and publishing fails, the Saga sits in `WAIT_PAYMENT` while the command never reached the broker.

**Solution:** inside **one orchestrator DB transaction**:

1. Insert the reply into `saga_inbox` keyed by unique `eventId`.
2. Lock/read Saga state; verify current state and expected `commandId`.
3. Choose the valid transition; update Saga state and Order state if needed.
4. Write the **next command or compensation command** to `saga_outbox`.
5. Mark the inbox reply `APPLIED`.
6. Commit the DB; **afterward** let the outbox relay publish.

### 12.2. Illustrative Handler Code with PostgreSQL Row Lock

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
class SagaReplyService {
    private final JdbcTemplate jdbc;
    private final SagaOutboxWriter outbox;

    SagaReplyService(JdbcTemplate jdbc, SagaOutboxWriter outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public void apply(SagaReply reply, String rawJson) {
        int inserted = jdbc.update("""
            INSERT INTO saga_inbox
              (event_id, saga_id, command_id,
               payload, handling_state)
            VALUES (?, ?, ?, CAST(? AS jsonb), 'RECEIVED')
            ON CONFLICT (event_id) DO NOTHING
            """,
            reply.eventId(), reply.sagaId(),
            reply.commandId(), rawJson);

        if (inserted == 0) {
            return; // This exact reply event was already recorded.
        }

        String state = jdbc.queryForObject("""
            SELECT state FROM saga_instance
            WHERE saga_id = ? FOR UPDATE
            """, String.class, reply.sagaId());

        if ("WAIT_INVENTORY".equals(state)
                && "InventoryReserved".equals(reply.kind())) {
            jdbc.update("""
                UPDATE saga_instance
                SET state = 'WAIT_PAYMENT',
                    reservation_id = ?,
                    state_version = state_version + 1,
                    updated_at = now(),
                    deadline_at = now() + interval '2 minutes'
                WHERE saga_id = ?
                """, reply.resourceId(), reply.sagaId());

            var newCommandId = UUID.randomUUID();
            var command = new SagaCommand(
                    newCommandId, reply.sagaId(), reply.orderId(),
                    "AuthorizePayment", 1, "PAY-" + reply.orderId(),
                    null, 0, java.time.Instant.now());

            outbox.append(reply.sagaId(), newCommandId,
                    "saga.commands.x", "payment.authorize", command);

            jdbc.update("""
                UPDATE saga_inbox
                SET handling_state = 'APPLIED', applied_at = now()
                WHERE event_id = ?
                """, reply.eventId());
            return;
        }

        // Other transitions are handled by the full reducer/state machine.
        // Never ACK and discard unexpected replies: retain for reconciliation.
        jdbc.update("""
            UPDATE saga_inbox
            SET handling_state = 'DEFERRED'
            WHERE event_id = ?
            """, reply.eventId());
    }
}
```

**This covers one specific branch**, not the full state machine. Branches for `InventoryRejected`, `PaymentAuthorized`, `PaymentDeclined`, `InventoryReleased`, and reconciliation must be implemented similarly per section 5; never mark business work complete with missing branches.

**Crucial detail on replaying replies:** because duplicate `eventId`s are already stored in `saga_inbox`, a reply marked `handling_state=DEFERRED` cannot simply be republished and expected to re-run: `ON CONFLICT DO NOTHING` would skip it. You need a **deferred-inbox processor** that reads `DEFERRED` rows and reapplies them once Saga state changes, or a handler path that re-evaluates existing inbox entries. Every replay must use row locks/CAS to guarantee transitions never apply twice.

### 12.3. Verify `commandId` and Branch Version Before Changing State

The handler in section 12.2 checks `sagaId`/`kind`/`state`, while production deployments must also verify **the reply belongs to the currently awaited command**, e.g., via an `expected_command_id` column on `saga_instance` (requires extending the schema) or a `saga_step` table recording `commandId`, step, attempt, and status.

Reasons:

- Stale replies from already completed steps can arrive later.
- A Saga may have retried a step with a new `commandId` after reconciliation.
- A buggy publisher may emit a valid `kind` with the wrong `sagaId`/`orderId`.
- Contradictory replies such as `PaymentAuthorized` and `PaymentDeclined` can occur during gateway timeouts/races; reconcile instead of blindly applying whichever arrived last.

**Never trust `sagaId` in a message alone as proof of authority.** Enforce producer identity/permissions on RabbitMQ, validate contracts, and match against the expected command; route invalid messages to audit/quarantine.

### 12.4. `@RabbitListener` for Saga Replies

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class SagaReplyListener {
    private final ObjectMapper json;
    private final SagaReplyService saga;

    SagaReplyListener(ObjectMapper json, SagaReplyService saga) {
        this.json = json;
        this.saga = saga;
    }

    @RabbitListener(
            id = "orderSagaReplies",
            queues = "saga.replies.q")
    public void onReply(Message message) {
        String raw = new String(
                message.getBody(), StandardCharsets.UTF_8);

        final SagaReply reply;
        try {
            reply = json.readValue(raw, SagaReply.class);
        }
        catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Malformed saga reply", ex);
        }

        if (reply == null
                || reply.eventId() == null
                || reply.sagaId() == null
                || reply.commandId() == null
                || reply.schemaVersion() != 1
                || reply.kind() == null) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid saga reply contract");
        }

        saga.apply(reply, raw);
        // Once local TX commits, container AUTO ACKs.
    }
}
```

The listener makes no long HTTP calls or direct publishes inside the transaction. `@Transactional` on `SagaReplyService` runs via Spring proxy; reply inbox, state, and outbox must share **the same DataSource and transaction manager**.

If the Saga row does not exist yet because a publisher emitted before local DB commit, `queryForObject` can throw; with a proper outbox design replies cannot arrive before Saga commit, yet replication/network bugs can still trigger anomalies. Classify those as **deferred/reconciliation** rather than hot-loop requeues.

## 13. Payment Participant: Idempotency Does Not End at RabbitMQ

Payment Service typically calls an external gateway. After sending a request, the gateway may **actually authorize** while the HTTP connection times out. If Payment Service immediately replies `PaymentDeclined`, the orchestrator may release inventory while funds remain held.

A stronger design:

```mermaid
flowchart TD
    C["AuthorizePayment command"] --> K["Lookup paymentOperationId"]
    K --> A{"Local result known?"}
    A -->|AUTHORIZED| R1["Reply PaymentAuthorized"]
    A -->|DECLINED| R2["Reply PaymentDeclined"]
    A -->|No result| G["Call gateway with stable idempotency key"]
    G --> H{"Provider result"}
    H -->|Authorized| S1["Persist AUTHORIZED + reply outbox"]
    H -->|Hard declined| S2["Persist DECLINED + reply outbox"]
    H -->|Timeout/ambiguous| U["Persist UNKNOWN<br/>reconcile provider status"]
    U --> Q["Query provider by operationId"]
    Q --> H
```

**Payment operation ID** must be durable; the gateway needs idempotency keys or a status query/reconciliation API. If the provider offers neither, you cannot promise "never charged twice" using only a Spring service's database inbox.

Compensation rules:

| Actual payment state | Proper compensation | Notes |
| --- | --- | --- |
| Not yet authorized | No void needed | Verify no transaction was created |
| Active authorization | `VoidPayment` / release hold | Provider call may be async |
| Already captured | `RefundPayment` | Refund is a new transaction with potential fees/settlement delay |
| Unknown provider state | **Reconcile first** | Never issue un-idempotent duplicate refunds |
| Already shipped / email sent | Cannot physically "undo" trivially | May require return flow / support / manual review |

**Compensation is a business step that can fail and requires retries, stable IDs, auditing, and sometimes human review.** Never mark a Saga `CANCELLED` while compensating commands remain unconfirmed.

## 14. Expiration, Late Replies, and Out-of-Order Handling

### 14.1. Timeout Does Not Mean Failure

Suppose `AuthorizePayment` was sent at 10:00 with deadline 10:02; by 10:02 no reply has arrived. Three possibilities exist:

1. The command never reached Payment Service (broker or publisher failure).
2. Payment Service is still processing and has not replied yet.
3. The gateway authorized, and the reply was delayed or lost.

Proper orchestration transitions `WAIT_PAYMENT → PAYMENT_UNKNOWN` and **reconciles**, rather than jumping straight to `ReleaseInventory` and abandoning a real authorization.

A scheduler can scan overdue Sagas:

```sql
SELECT saga_id, order_id, state, deadline_at
FROM saga_instance
WHERE state IN ('WAIT_INVENTORY', 'WAIT_PAYMENT',
                'WAIT_RELEASE', 'PAYMENT_UNKNOWN')
  AND deadline_at < now()
ORDER BY deadline_at
FOR UPDATE SKIP LOCKED
LIMIT 100;
```

**Selecting alone is not enough:** the worker must update state / extend deadline and write action outbox rows **inside the same transaction**, then commit. Across multiple instances, `SKIP LOCKED` prevents simultaneous claims, though retries can still repeat after timeouts; commands must be idempotent.

### 14.2. Distinguishing Retries, Duplicates, and Late Replies

| Scenario | Proper handling |
| --- | --- |
| Same `eventId` received twice | Unique inbox → applied once |
| Two replies with different `eventId`s for the same `commandId`/outcome | Deduplicate at command/step level, not event ID alone |
| Reply arrives before Saga reaches expected state | Store `DEFERRED`, re-evaluate when state advances |
| Reply arrives after Saga already completed | Audit; if non-conflicting, mark `IGNORED` |
| Late `PaymentAuthorized` after cancellation decision | Reconcile, void/refund as needed; **never silently drop** |
| Contradictory `Authorized` and `Declined` outcomes | Query provider / source of truth; alert |
| Saga exceeded SLA with compensation still pending | State `COMPENSATING`/`MANUAL_REVIEW`; never report cancelled successfully |

### 14.3. Broker Message Order Does Not Replace a State Machine

RabbitMQ queues follow enqueue/delivery ordering rules, yet **multiple consumers, retries, redeliveries, and separate queues** can alter completion and reply arrival order. Never rely solely on `@RabbitListener` invocation order.

To reduce races:

- Partition the state machine by `sagaId` with row locks/CAS on the Saga record.
- Tag every reply with `commandId` and `sagaId`; verify against the expected step.
- If strict per-Saga ordering is required, partition by `sagaId` into ordered queues/shards/serial consumers or serialize per Saga in DB/workers—**while still keeping idempotency**.
- Maintain a `DEFERRED` inbox, timeout reconciliation, and manual investigation tooling for anomalies.

## 15. Retries, Dead-Lettering, and Ensuring Replies Are Never Lost

### 15.1. Three Failure Categories

| Error type | Examples | Strategy |
| --- | --- | --- |
| **Transient infrastructure** | Broker disconnect, DB timeout, HTTP 503 | Bounded retries with backoff; preserve outbox and idempotency keys |
| **Business rejection** | Out of stock, card genuinely declined | Emit `InventoryRejected`/`PaymentDeclined` reply so Saga decides |
| **Poison message / contract** | Malformed JSON, unsupported `schemaVersion`, missing IDs | Reject without requeue, DLQ/quarantine + alert |

**Never use a RabbitMQ DLQ as a business path instead of a `PaymentDeclined` reply.** DLQs are for infrastructure/contract-level undeliverable messages; Saga business outcomes must be explicit, identifiable, durably persisted events/replies.

Spring Boot retry configs vary across versions; the essentials are:

- Bound retry counts and configure backoff.
- Never infinitely requeue parse errors.
- Preserve stable IDs and idempotent transactions across retries.
- Isolate poison messages so they never block the queue.
- Quorum queue delivery limits can dead-letter messages after repeated failures; check behavior for your **RabbitMQ version and `basic.reject` vs. `basic.nack`** (behavior changed in RabbitMQ 4.3)—never design around an unverified assumption.
- If a DLQ holds critical commands, establish replay/quarantine ownership and auditing. **A message in a DLQ does not mean the Saga has been compensated.**

### 15.2. Quorum Queues and Dead-Letter Safety

In clustered RabbitMQ, dead-letter routing can fail if the destination queue is unavailable. Quorum queues support an **at-least-once** dead-letter strategy via internal confirms when properly configured; the default strategy may be **at-most-once** depending on version/config. Never assume "having a DLX" guarantees zero message loss. <https://www.rabbitmq.com/docs/dlx>

**End-to-end reliability** spans source publish, queue routing, consumer ACK, local transaction, Saga state, and compensation. Any link can fail independently.

## 16. Why Not Use Long Synchronous RPC Instead of a Saga?

Spring AMQP supports request–reply via `RabbitTemplate.convertSendAndReceive(...)`, which fits short timeouts or immediate answers. However, never hold an HTTP request or DB transaction open across a 5–10 minute chain:

```text
POST /orders
  └── wait Inventory RPC
      └── wait Payment RPC
          └── wait Shipping RPC
              └── wait Refund RPC on failure
```

Risks:

- HTTP clients time out while real execution keeps running.
- Threads and connections stay pinned, risking exhaustion.
- One step timing out does not prove side effects never occurred.
- Hard to resume after pod restarts; in-RAM progress is volatile.
- No durable state machine for investigation or step-by-step compensation.

With a Saga, the API can return:

```http
HTTP/1.1 202 Accepted
Location: /orders/ORD-2026-1007/saga

{
  "orderId": "ORD-2026-1007",
  "sagaId": "2d291eef-8e0a-4577-aee7-0d8f1a66b58c",
  "status": "PENDING"
}
```

Clients poll status or receive notifications appropriately. **HTTP `202` is not proof the order is confirmed.** UX must clearly display pending, cancelling, and manual-review states.

Short request–reply calls can still live inside a single participant (e.g., querying gateway status), whereas **Saga decisions** must be persisted to survive timeouts and restarts.

## 17. Observing Sagas as Business Processes

RabbitMQ metrics like ready/unacked/DLQ are essential, yet **empty queues do not mean all Sagas completed**. Every command could be ACKed while a participant forgot to flush its reply outbox—leaving Sagas stuck indefinitely.

### 17.1. Minimal Metrics and Logs

| Layer | Signals | Questions answered |
| --- | --- | --- |
| Saga DB | Saga counts by `state`, oldest pending age | Are any workflows stuck? |
| Saga transitions | `saga_transition_total{from,to,result}` | Which branches fail or stall? |
| Outbox | Unsent rows, oldest unsent age, retries | Are commands/replies failing to reach the broker? |
| RabbitMQ | Confirm ACK/NACK/returns, queue ready/unacked | Are messages routing and draining? |
| Listener | Handler success/failure, redeliveries | Is there a retry storm? |
| Participant DB | Reservation/payment operation statuses | Did side effects commit? |
| Compensation | Pending/failed/manual counts | Are resources stuck held or refunds pending? |
| Gateway | Authorize/void/refund outcomes, ambiguous counts | Are payments stuck unknown? |

Structured logs should include `sagaId`, `orderId`, `commandId`, `eventId`, `step`, `outcome`, `attempt`, and correlation/trace IDs. **Never use `sagaId` or `orderId` as metric labels** when cardinality is high; keep them in access-controlled logs/traces.

### 17.2. Alerts Should Reflect Business SLOs

| Condition | Suggested alert trigger |
| --- | --- |
| Saga `WAIT_PAYMENT` exceeds SLA | Overdue Saga count steadily rising |
| Prolonged `PAYMENT_UNKNOWN` | Unreconciled beyond bounded attempts/time |
| Stuck compensation | `WAIT_VOID`/`WAIT_RELEASE` past threshold with failed retries |
| Outbox backlog | Oldest unsent command/reply > X minutes, confirms/returns failing |
| Stuck RabbitMQ queue | `ready > 0` with `consumer count = 0` or `unacked` climbing without draining |
| DLQ entries appearing | Schema/poison errors needing quarantine and intervention |
| Repeated Saga transitions | Rising CAS conflicts or duplicates—possible ordering bug |

X minutes is **business-SLA specific**, with no universal number. A single transient retry is rarely an incident; an unresolved ambiguous payment authorization outranks merely bumping consumer concurrency.

### 17.3. State Operators Need

A lookup view by `sagaId` should display:

1. Current Order and Saga state/version.
2. Completed steps and real side-effect IDs.
3. `commandId`/`eventId`, outbox publish timestamps, confirms, and replies.
4. Retries, timeouts, deferred events, DLQs, or schema errors.
5. Required, completed, and human-approved compensations.
6. Audited **reconcile/replay** actions—never a blind "force success" button.

## 18. Testing Sagas Against Real Failure Windows

A unit test asserting only `verify(rabbitTemplate).convertAndSend(...)` proves nothing about transactions, outboxes, or ACKs. Run real PostgreSQL and RabbitMQ via Testcontainers for integration tests, plus fault hooks at each boundary. Testcontainers isolates brokers/DBs; use Awaitility instead of fixed `Thread.sleep`.

### 18.1. Mandatory Test Matrix

| ID | Scenario | Invariant to assert |
| --- | --- | --- |
| SG-01 | Normal Saga start | Order `PENDING` + Saga `WAIT_INVENTORY` + one outbox command commit together |
| SG-02 | DB error before start commit | No partial Order, Saga, or outbox row |
| SG-03 | Relay sends command, confirm lost | Retries **same `commandId`**; Inventory reserves once |
| SG-04 | Inventory commits stock, ACK lost | Redelivery; stock deducted only once |
| SG-05 | `InventoryReserved` arrives twice | Saga enters `WAIT_PAYMENT` once; only one logical authorize command |
| SG-06 | Out of stock | No authorize command emitted; Order `CANCELLED` |
| SG-07 | `PaymentAuthorized` | Saga `COMPLETED` and Order `CONFIRMED` |
| SG-08 | Explicit `PaymentDeclined` | Emits `ReleaseInventory`; `CANCELLED` only after `InventoryReleased` |
| SG-09 | Gateway timeout after real authorize | Saga `UNKNOWN`, reconciles, never blindly releases |
| SG-10 | Late `PaymentAuthorized` after cancel | Voids/refunds per state instead of dropping event |
| SG-11 | `ReleaseInventory` delivered twice | Stock restored only once |
| SG-12 | Two coordinator replicas receive same Saga event | Row lock/CAS guarantees transition and outbox happen once |
| SG-13 | Out-of-order reply | Stored `DEFERRED` and applied once state matches |
| SG-14 | Malformed / untrusted message | Rejected/DLQed; Saga untouched |
| SG-15 | Orchestrator crashes between DB commit and ACK | Reply redelivery does not repeat transition |
| SG-16 | Critical event hits DLQ/quarantine | Saga stays pending/alerted, never "auto-completes" |
| SG-17 | Compensation cannot complete | `MANUAL_REVIEW` + audit, never falsely marked `CANCELLED` |
| SG-18 | Rolling upgrade of producer/consumer | Old and new versions interoperate compatibly |

### 18.2. Unit Testing the Pure State Machine

Separate the decision logic `reduce(currentState, reply, expectedCommandId)` from DB I/O. Example pseudocode:

```java
Transition onReply(State state, SagaReply reply) {
    if (state == WAIT_INVENTORY
            && reply.kind().equals("InventoryReserved")) {
        return Transition.to(WAIT_PAYMENT)
                .send("AuthorizePayment");
    }
    if (state == WAIT_PAYMENT
            && reply.kind().equals("PaymentDeclined")) {
        return Transition.to(WAIT_RELEASE)
                .send("ReleaseInventory");
    }
    return Transition.deferOrQuarantine();
}
```

This is **pseudocode** using custom `State` and `Transition` types. Unit tests verify transition-table completeness, while integration tests remain required to verify **state + inbox + outbox commit atomically**.

### 18.3. Integration Tests with RabbitMQ/PostgreSQL

Useful scenarios:

1. Run real PostgreSQL to test transactions, unique constraints, and `SELECT FOR UPDATE`.
2. Run real RabbitMQ to test exchanges/queues/bindings, confirms, returns, consumer ACKs, and DLQs.
3. When starting a Saga, ensure DB rows **commit** before the relay reads them; avoid putting `@Transactional` on the end-to-end test method itself, which hides uncommitted rows from relay threads.
4. Send the same reply event twice; wait for both deliveries to be processed and assert **only one transition** and one new command per business operation.
5. Inject an exception **after participant DB commit but before ACK** and redeliver; assert stock and reservations did not duplicate.
6. Stop the broker after publish before confirm, then restart; assert the Saga resumes without losing intent or applying duplicate effects.
7. Test a payment timeout where the gateway sandbox actually authorized, ensuring the Saga enters `RECONCILING` rather than releasing prematurely.
8. Test release/void retries by idempotency key and escalation to `MANUAL_REVIEW` past thresholds.

**Never mock `RabbitTemplate` to "prove" RabbitMQ routing, publisher confirms, or redelivery.** Mocks fit code-branch unit tests; Testcontainers and fault injection are essential for real messaging guarantees.

## 19. Very Common Anti-Patterns

**1. Orchestrator writes directly to participant databases.** Breaks data-ownership boundaries, creates tight coupling, and disguises a multi-DB transaction as a Saga.

**2. Publishing commands directly inside a local DB transaction.** RabbitMQ and DBs do not commit atomically; use an outbox to persist publishing intent alongside state.

**3. Participant calls `RabbitTemplate` to send a reply before committing its DB.** The reply can arrive before the side effect commits; participants need a reply outbox inside **their own local transaction**.

**4. Timeout = failure.** Especially dangerous with payments; always reconcile actual status before voiding, refunding, or releasing.

**5. Compensating by "deleting" committed records.** Most domains require audit trails, explicit compensating entries, and external side-effect handling rather than pretending events never occurred.

**6. Retries generating new `commandId` or `paymentOperationId` values.** Can reserve stock or charge twice; preserve durable idempotency keys.

**7. Deduplicating solely on `messageId`.** If an upstream bug sends the same business operation under a different `messageId`, side effects duplicate; enforce uniqueness on business keys too.

**8. Receiving an early reply, ACKing, and discarding it.** Can stall the Saga indefinitely; store `DEFERRED`, enforce per-Saga ordering, or trigger replay/alerts.

**9. Expecting multiple listeners on one queue to broadcast.** Replicas of one consumer group **compete** for messages; if two groups need an event, bind two queues.

**10. Treating a DLQ as compensation.** Dead-lettering only handles undeliverable/poison messages; it never reverses committed business effects.

**11. Hot-retrying on DB/API failures.** Rapid loops overload dependencies, prolong Sagas, and prematurely exhaust deliveries into DLQs; configure policy-based retries/backoff backed by durable state.

**12. Wrapping an entire Saga in one long transaction / HTTP wait.** Holds DB locks and threads unnecessarily; keep every step a short local transaction.

**13. Neglecting message contract versioning.** Rolling deployments run old and new code side by side; plan `schemaVersion` compatibility and state-machine migrations.

**14. Testing only the happy path.** You must test lost confirms, post-commit/pre-ACK crashes, duplicates, out-of-order arrivals, late replies, compensation failures, and operator workflows.

## 20. Spring AMQP Saga Design Checklist

- [ ] Defined which service owns **business state** and which owns **Saga coordination**?
- [ ] Chosen choreography vs. orchestration based on complexity, not framework preference alone?
- [ ] Defined **terminal success/failure** and **intermediate compensation/`UNKNOWN`** states?
- [ ] Every command/reply carries `sagaId`, `commandId`, `eventId`, business keys, and `schemaVersion`?
- [ ] Each service's transaction **touches only local data**, never blocking on RabbitMQ/HTTP inside long transactions?
- [ ] State transitions, inbox, and next outbox commands commit in **one DB transaction**?
- [ ] Participants commit side effects and reply outbox rows in **one DB transaction**?
- [ ] Publishers check both **confirms and mandatory returns**, preserving stable IDs on retry?
- [ ] Consumers enforce uniqueness at both message **and** business-operation levels?
- [ ] Compensating actions are idempotent, retried with deadlines, audited, and escalate unrecoverable errors?
- [ ] Ambiguous timeouts **reconcile** instead of assuming failure and triggering premature refunds?
- [ ] Late replies, duplicates, contradictory outcomes, and out-of-order events have explicit states/policies?
- [ ] Broker queue types, DLX/DLQ, permissions, retry/backoff, and dead-letter safety tested?
- [ ] Metrics cover Sagas by state, oldest pending, outbox age, pending compensations, and business outcomes?
- [ ] Fault windows tested: post-commit/pre-ACK, lost publisher confirms, and coordinator restarts?
- [ ] Contracts and state machines remain backward-compatible while old and new versions run concurrently?
- [ ] Safe `MANUAL_REVIEW`/replay procedures exist, never "forcing completion" without reconciling side effects?

**Conclusion:** A Saga is not a feature enabled by an annotation in Spring AMQP. It is a **business coordination pattern** built from **local transactions**, command/event messages, an explicit state machine or choreography, **transactional outbox + idempotent inbox**, deadlines/reconciliation, and **compensation**. `RabbitTemplate`, `@RabbitListener`, and RabbitMQ provide the messaging transport; correctness comes from crisp data boundaries, outcome verification, duplicate tolerance, and recovery paths when steps fail or arrive late.

## References

- [Microservices.io — Saga Pattern](https://microservices.io/patterns/data/saga.html): Saga definition, choreography vs. orchestration, local transactions, and compensating actions.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): atomically persisting state and publish intent; relays may duplicate.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html): deduplicating by message/business key inside local DB transactions.
- [Spring AMQP Reference — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, best-effort one-phase commit, and `RabbitTransactionManager`/XA limits.
- [Spring AMQP Reference — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms/returns, `CorrelationData`, and mandatory routing.
- [Spring AMQP Reference — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): listener errors, retry/requeue, and container exception handling.
- [Spring AMQP Reference — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledgements, prefetch, and consumer settings.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): guarantee limits and connection/ACK loss windows.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): how messages are dead-lettered, routing, and safety caveats across queues.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits, at-least-once dead-lettering, and version-specific behavior.
