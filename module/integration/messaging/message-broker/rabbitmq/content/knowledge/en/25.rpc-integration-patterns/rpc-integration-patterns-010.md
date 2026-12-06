# Orchestrated Sagas over RabbitMQ and business logic boundaries

An e-commerce order is only confirmed when both **inventory reservation** and **payment authorization** succeed. These two actions typically belong to independent services owning separate databases. If stock has been reserved and payment is declined, the system must release the reserved stock. If a service does not respond, the system must not assume the operation failed or never occurred.

A **Saga** coordinates multiple **local transactions** to execute a long-running business process, including **compensating** steps when a step cannot complete. In **orchestration saga**, a coordinator persists workflow state, sends **commands** to participating services, and handles **outcome events** to decide the next step. **RabbitMQ** transports commands and events asynchronously; it **does not guarantee business consistency by itself**, does not roll back multiple service databases, and does not decide compensations.

This lesson belongs to the **RPC and integration patterns** chapter in the RabbitMQ module. We will clarify responsibility boundaries across the orchestrator, business services, and message broker; build a Spring Boot/AMQP 0-9-1 example with exchanges, queues, bindings, and routing; and then layer on transactional outbox, inbox/idempotency, publisher confirms, consumer ACKs, timeouts, retries, DLQs, and real failure scenarios.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **saga orchestration**, saga choreography, synchronous RPC, and distributed transactions/2PC.
2. Identify **who owns business rules**, who decides step ordering, who manages inventory/funds, and who owns message delivery.
3. Design a state machine for `ReserveInventory → AuthorizePayment → ConfirmOrder` and the `ReleaseInventory` compensation branch on payment failure.
4. Create a RabbitMQ topology with **dedicated command queues per participant** and an **event queue for the orchestrator**.
5. Propagate `sagaId`, `messageId`, `causationId`, and versions; handle duplicate, out-of-state, or late messages.
6. Explain and apply **transactional outbox + inbox**, publisher confirms/returns, and ACKs after local transactions.
7. Separate transient errors, business rejections, uncertain timeouts, and cases requiring manual intervention.
8. Evaluate risks around compensation, concurrency, isolation, DLQs, and multi-instance orchestrator recovery.

## 2. Why isn't a single database transaction enough?

Suppose each service manages its own data:

| Service | Owned data | Local transaction |
|---|---|---|
| **Order / Saga orchestrator** | Orders, saga state, sent/received steps | Create `PENDING` order; update state; write outbox |
| **Inventory** | Available quantities, reservations by order/saga | Reserve or release stock |
| **Payment** | Payment authorizations, PSP transaction state | Create authorization, void/refund per payment rules |
| **RabbitMQ** | Exchanges, queues, bindings, message deliveries | Route/persist/deliver messages per configuration |

A database transaction inside the Order service **does not** span the Inventory and Payment databases. If the Order service issues `ReserveInventory` and then `AuthorizePayment`, a failure in step two cannot be undone simply by running `ROLLBACK` on Order's SQL transaction: the reserved stock is an effect committed in **another database**.

A Saga creates a **sequence of local transactions**, then drives forward progress or compensating steps to reach an **acceptable business state**. This is **eventual consistency**, not an ACID transaction spanning all participants.

**Boundary distinctions:**

- RabbitMQ **knows how to deliver and confirm deliveries**; it does not know whether `stockReserved` satisfies business rules.
- Inventory **decides whether stock is sufficient and can be reserved**; the orchestrator does not directly decrement inventory tables.
- Payment **decides whether an authorization/void/refund is valid**; the orchestrator does not mark payment successful merely upon receiving a broker ACK.
- The orchestrator **knows step ordering and decides whether to proceed or compensate**; it does not own stock math, payment gateway logic, or shipping algorithms.

## 3. How does orchestration differ from choreography and RPC?

| Criterion | Saga orchestration | Saga choreography | RPC / request-reply |
|---|---|---|---|
| Who knows the entire workflow? | **Orchestrator** | Distributed across subscribers | Typically the caller |
| Communication | Asynchronous commands and outcome events | Domain events triggering subsequent steps | Correlated request and response |
| Long-term progress management | Saga state machine | Requires correlation/aggregated observability | Usually single-call timeout |
| Compensation | Orchestrator sends compensation commands | Participants react to failure events | Caller handles errors/rollback itself |
| Key risks | Bloated orchestrator / single point of failure without durable state and HA | Implicit coupling via events, hard to see global flow | Timeouts, synchronous coupling, long-held requests |
| Best suited for | Multi-step flows with ordering, conditions, timeouts, compensation | Small, relatively independent flows | Fast queries or operations needing immediate answers |

One system can use **RabbitMQ RPC** for quick queries, **pub/sub** to broadcast `OrderConfirmed` events to interested parties, and **saga orchestration** for order creation. The three patterns are not mutually exclusive.

### Commands vs. domain events

- **Command**: asks a specific party to act, e.g., `ReserveInventory` sent to Inventory. One consumer group owns the command queue and competes to process it; you do not want every service executing this command.
- **Outcome event**: a fact that occurred, e.g., `InventoryReserved` or `PaymentDeclined`. The orchestrator subscribes to decide the next step; other services can subscribe for analytics/monitoring if appropriate.
- **Final saga integration event**: `OrderConfirmed` or `OrderCancelled` for external consumers, emitted only after the corresponding business state is committed.

A message carrying `correlationId` does not automatically become RPC. An orchestrator can receive asynchronous outcomes over minutes or hours without keeping an HTTP request or Java thread blocked.

## 4. Business example: create order, reserve inventory, and authorize payment

We use a **reserve stock first, authorize payment second** flow to illustrate compensation.

```mermaid
sequenceDiagram
    participant O as Order / Saga Orchestrator
    participant Q as RabbitMQ
    participant I as Inventory
    participant P as Payment
    O->>O: Save Order PENDING + Saga AWAIT_INVENTORY
    O->>Q: Command ReserveInventory (sagaId)
    Q->>I: ReserveInventory
    I->>I: Local transaction: reserve stock
    I->>Q: Event InventoryReserved
    Q->>O: InventoryReserved
    O->>O: Saga AWAIT_PAYMENT
    O->>Q: Command AuthorizePayment
    Q->>P: AuthorizePayment
    alt Payment authorized
        P->>Q: Event PaymentAuthorized
        Q->>O: PaymentAuthorized
        O->>O: Order CONFIRMED, Saga COMPLETED
    else Payment declined by business rule
        P->>Q: Event PaymentDeclined
        Q->>O: PaymentDeclined
        O->>O: Saga RELEASING_INVENTORY
        O->>Q: Command ReleaseInventory
        Q->>I: ReleaseInventory
        I->>I: Local transaction: release reservation
        I->>Q: Event InventoryReleased
        Q->>O: InventoryReleased
        O->>O: Order CANCELLED, Saga COMPENSATED
    end
```

### Two error branches are not alike

| Error / outcome | Correct decision |
|---|---|
| `InventoryReservationRejected` due to out-of-stock | Cancel order; **do not** send `AuthorizePayment` |
| `InventoryReserved` | Advance state and send `AuthorizePayment` |
| Explicit `PaymentDeclined` due to card decline | Send `ReleaseInventory` to undo reservation |
| Payment command times out; unknown whether PSP processed it | **Do not automatically assume Declined**; query status/idempotency before retrying or compensating |
| `PaymentAuthorized` | Confirm order if state permits; prepare void/refund if downstream steps fail later |
| `InventoryReleased` during compensation | Complete `CANCELLED/COMPENSATED` |
| `ReleaseInventory` repeatedly fails | Keep saga in incomplete compensation state, controlled retry/alert/manual review |

**Compensation is not a physical time-travel rollback.** `ReleaseInventory` is **a new local transaction** mutating reservation state; it can fail, arrive late, or require safe retries. For payments, `VoidAuthorization` and `RefundPayment` are two distinct operations with different rules, fees, and states. Never issue a refund for an uncaptured authorization.

## 5. Business logic boundaries: who decides what?

A common architectural anti-pattern is letting the orchestrator read Inventory or Payment databases directly and update results itself. That breaks data ownership boundaries.

| Action | Proper owner | What the orchestrator should do |
|---|---|---|
| Check stock availability, decrement available, create reservation | **Inventory** | Send `ReserveInventory` and wait for event |
| Evaluate card, call PSP, manage authorizations | **Payment** | Send `AuthorizePayment` and wait for event |
| Check whether `Order` may confirm once prerequisites hold | **Order domain** | Enforce confirmation rules inside Order service transaction |
| Determine next step, retries, workflow timeouts/compensation | **Saga orchestrator** | Maintain state machine and issue next commands |
| Message routing, queues, redeliveries, publisher confirms | **RabbitMQ** | Configure and react to broker feedback |
| Send email after order confirms | **Notification** | Consume `OrderConfirmed`; stay out of reservation steps |

The orchestrator can **live inside the Order service** because Order owns order state and the ordering workflow. You do not need a monolithic "god service" orchestrating every enterprise process. Scope one orchestrator per **business process/bounded context**, keeping payment algorithms, shipping calculations, and inventory SQL out of it.

### Explicit invariants

- **Never confirm an order** without both matching `InventoryReserved` and `PaymentAuthorized` for that saga.
- **Never send payment authorization** after `InventoryReservationRejected`.
- **Never release stock twice** and double-increment inventory.
- **Never authorize/capture payment twice** when a command is redelivered.
- **Never mark `CANCELLED`** before required compensations are confirmed, unless using a distinct `CANCEL_PENDING` state.
- A late success event must never move a saga from `CANCELLED` back to `CONFIRMED`.

Enforce invariants inside the **guarded domain model/state machine**, not by relying solely on callback ordering or exchange routing.

## 6. Saga state machine

A saga needs a durable row holding `sagaId`, `orderId`, state, version, and deadline timestamp. For example:

```mermaid
stateDiagram-v2
    [*] --> AWAIT_INVENTORY: Start / ReserveInventory
    AWAIT_INVENTORY --> AWAIT_PAYMENT: InventoryReserved / AuthorizePayment
    AWAIT_INVENTORY --> CANCELLED: InventoryRejected
    AWAIT_PAYMENT --> COMPLETED: PaymentAuthorized / ConfirmOrder
    AWAIT_PAYMENT --> RELEASING_INVENTORY: PaymentDeclined / ReleaseInventory
    RELEASING_INVENTORY --> COMPENSATED: InventoryReleased / CancelOrder
    AWAIT_INVENTORY --> NEEDS_RECONCILIATION: Timed out / Query inventory
    AWAIT_PAYMENT --> NEEDS_RECONCILIATION: Timed out / Query payment
    RELEASING_INVENTORY --> MANUAL_REVIEW: Compensation failed persistently
    NEEDS_RECONCILIATION --> AWAIT_INVENTORY: Known not applied, retry safely
    NEEDS_RECONCILIATION --> AWAIT_PAYMENT: Inventory known reserved
    NEEDS_RECONCILIATION --> RELEASING_INVENTORY: Confirmed business decline
```

In this simplified model:

| State | Meaning | Valid event | Action after transaction |
|---|---|---|---|
| `AWAIT_INVENTORY` | Sent reserve; awaiting outcome | `InventoryReserved` | Persist `AWAIT_PAYMENT` and outbox `AuthorizePayment` |
| `AWAIT_INVENTORY` | — | `InventoryRejected` | Persist `CANCELLED` |
| `AWAIT_PAYMENT` | Inventory reserved | `PaymentAuthorized` | Persist `COMPLETED`, Order `CONFIRMED`, outbox `OrderConfirmed` |
| `AWAIT_PAYMENT` | — | `PaymentDeclined` | Persist `RELEASING_INVENTORY`, outbox `ReleaseInventory` |
| `RELEASING_INVENTORY` | Compensating | `InventoryReleased` | Persist `COMPENSATED`, Order `CANCELLED` |
| Terminal states | Finished | Duplicate already-processed event | Safely ignore, emit no new commands |
| Any state | Unexpected/late event | Conflicting outcome | Reconcile or escalate; **never blindly advance state** |

**Note on late events:** `PaymentAuthorized` arriving after the orchestrator thinks it timed out must be handled against Payment's actual state, possibly requiring `VoidAuthorization` rather than silently ignoring it. The table above covers the nominal branches; **a timeout is not yet a business failure**.

### Never use RabbitMQ delivery tags as state versions

`deliveryTag` only has meaning on a single AMQP channel. `saga.version` is the **domain aggregate** version used to guard concurrent updates (optimistic locking) across multiple orchestrator instances. The two are completely independent.

## 7. Message contract design: identity and correlation

A saga-related message should contain at least:

```json
{
  "messageId": "evt-9f73",
  "sagaId": "saga-a3e2",
  "orderId": "order-1001",
  "type": "InventoryReserved",
  "causationId": "cmd-6210",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:00:00Z",
  "payload": {
    "reservationId": "res-481",
    "sku": "SKU-7",
    "quantity": 2
  }
}
```

| Field | Function | Principle |
|---|---|---|
| `messageId` | Identifies **one command/event instance** for dedup | Retries of the same effect keep the command ID stable; new events get new event IDs |
| `sagaId` | Links all commands/events in **one saga execution** | Unchanged throughout the workflow |
| `orderId` | Business aggregate | Never use internal queue IDs as order IDs |
| `type` | Command/event type | Explicit versioning and contract |
| `causationId` | Which message caused the current message | Enables tracing causal chains |
| `schemaVersion` | Producer-consumer compatibility | Requires a schema evolution plan |
| `occurredAt` | Event occurrence timestamp | Consistent UTC format; does not replace state ordering |
| `payload` | Minimal necessary data | Avoid placing card numbers, tokens, or sensitive PII in every queue |

You can map `AMQP MessageProperties.messageId` to the envelope's `messageId` and `correlationId` to `sagaId` for tracing convenience. **However, the broker does not verify or enforce uniqueness on these values**; the application must generate and validate them.

A saga must attach to **an existing order**. If two create-order requests carry the same idempotency key, the Order service must prevent creating two different sagas for the same business request (e.g., a unique constraint on `clientRequestId`).

## 8. RabbitMQ topology: dedicated commands, shared events

In this example, we use:

- **`demo.saga.commands`**: **direct exchange**. One command routes to a specific participant's queue.
- **`demo.saga.events`**: **topic exchange**. Inventory/Payment publish outcome events; the orchestrator subscribes via binding patterns.
- **`demo.saga.inventory.commands.q`**: queue consumed only by Inventory.
- **`demo.saga.payment.commands.q`**: queue consumed only by Payment.
- **`demo.saga.orchestrator.events.q`**: queue where the Order/Saga orchestrator consumes outcomes.
- **`demo.saga.dead`** and DLQs: isolate malformed/unprocessable messages, not automatic business compensation.

```mermaid
flowchart TB
    O["Order Saga Orchestrator"] -->|inventory.reserve / inventory.release| C["Direct: demo.saga.commands"]
    O -->|payment.authorize| C
    C -->|inventory.reserve or inventory.release| IQ["Inventory command queue"]
    C -->|payment.authorize| PQ["Payment command queue"]
    IQ --> I["Inventory service"]
    PQ --> P["Payment service"]
    I -->|inventory.reserved / inventory.rejected / inventory.released| E["Topic: demo.saga.events"]
    P -->|payment.authorized / payment.declined| E
    E -->|inventory.* and payment.*| OQ["Orchestrator event queue"]
    OQ --> O
    IQ -.->|poison message| D["Dead-letter exchange and DLQs"]
    PQ -.->|poison message| D
    OQ -.->|poison message| D
```

**Why three queues instead of one shared queue?** Inventory commands must not be processed by Payment. Each participant has its own permissions, prefetch, latency profile, and retry strategy. The orchestrator reads events from its own queue so outcomes are not lost if it restarts briefly.

**Why use a topic exchange for events?** Bindings `inventory.*` and `payment.*` deliver outcome events to the orchestrator. Observing services like Analytics can declare a **separate queue** to receive copies without competing with the orchestrator on the same queue.

RabbitMQ only evaluates routing keys and bindings. Checking whether `inventory.reserved` belongs to an active `sagaId` is the **state machine's** responsibility.

## 9. Spring Boot: environment and dependencies

The lab uses **Spring Boot 3.5, Java 17+**, AMQP 0-9-1, with dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Spring Boot 4.x packages its RabbitMQ AMQP 0-9-1 starter differently; choose the dependency matching your target version docs. The code below uses stable APIs from `org.springframework.amqp.core`, `RabbitTemplate`, and `@RabbitListener`.

Start local RabbitMQ:

```bash
docker run -d --name rabbitmq-saga-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Access Management at `http://localhost:15672` (local brokers usually default to `guest/guest`). Never use default accounts or unencrypted TCP ports in production.

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
        default-requeue-rejected: false
```

`AUTO` in Spring means **ACK after the listener succeeds**. It is **not** broker auto-ack before processing. On failure, `default-requeue-rejected=false` rejects/NACKs without requeue; to avoid losing failed messages, pair it with DLX/DLQ and appropriate retries. Critical business commands should never fall straight into a DLQ and be forgotten.

## 10. Declaring topology in Spring AMQP

To keep the lab self-contained, one project defines all topology. In production, **each service owns its own queues and topology**, or uses a provisioning pipeline with an agreed contract; runtime services receive only the minimal required permissions.

Create `SagaTopology.java`:

```java
package example.saga;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SagaTopology {
    public static final String COMMANDS = "demo.saga.commands";
    public static final String EVENTS = "demo.saga.events";
    public static final String DEAD = "demo.saga.dead";

    public static final String INVENTORY_Q =
            "demo.saga.inventory.commands.q";
    public static final String PAYMENT_Q =
            "demo.saga.payment.commands.q";
    public static final String ORCHESTRATOR_Q =
            "demo.saga.orchestrator.events.q";

    @Bean
    Declarables sagaDeclarables() {
        DirectExchange commands = new DirectExchange(COMMANDS, true, false);
        TopicExchange events = new TopicExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DEAD, true, false);

        Queue inventory = QueueBuilder.durable(INVENTORY_Q)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("inventory.failed")
                .build();
        Queue payment = QueueBuilder.durable(PAYMENT_Q)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("payment.failed")
                .build();
        Queue orchestrator = QueueBuilder.durable(ORCHESTRATOR_Q)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("orchestrator.failed")
                .build();

        Queue inventoryDlq = QueueBuilder
                .durable("demo.saga.inventory.dlq").build();
        Queue paymentDlq = QueueBuilder
                .durable("demo.saga.payment.dlq").build();
        Queue orchestratorDlq = QueueBuilder
                .durable("demo.saga.orchestrator.dlq").build();

        return new Declarables(
                commands, events, dead,
                inventory, payment, orchestrator,
                inventoryDlq, paymentDlq, orchestratorDlq,

                BindingBuilder.bind(inventory).to(commands)
                        .with("inventory.reserve"),
                BindingBuilder.bind(inventory).to(commands)
                        .with("inventory.release"),
                BindingBuilder.bind(payment).to(commands)
                        .with("payment.authorize"),

                BindingBuilder.bind(orchestrator).to(events)
                        .with("inventory.*"),
                BindingBuilder.bind(orchestrator).to(events)
                        .with("payment.*"),

                BindingBuilder.bind(inventoryDlq).to(dead)
                        .with("inventory.failed"),
                BindingBuilder.bind(paymentDlq).to(dead)
                        .with("payment.failed"),
                BindingBuilder.bind(orchestratorDlq).to(dead)
                        .with("orchestrator.failed")
        );
    }
}
```

Multiple bindings on the same queue **do not make the broker store multiple copies of the same message in that queue**. Producers publish once to the exchange; bindings determine destinations.

In production, prefer managing DLX/TTL parameters via **RabbitMQ policies** when operational adjustments are needed; hard-coded x-arguments on existing queues can trigger `PRECONDITION_FAILED` if redeclared inequivalently.

## 11. Lab message format and its limits

To stay focused on the saga, the runnable example below uses **fixed-format text strings** instead of building full schemas and converters. Create `SagaWire.java`:

```java
package example.saga;

public record SagaWire(
        String sagaId,
        String orderId,
        String type,
        String scenario) {

    public String encode() {
        return String.join("|", sagaId, orderId, type, scenario);
    }

    public static SagaWire decode(String text) {
        String[] fields = text.split("\\|", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("Malformed saga message");
        }
        return new SagaWire(
                fields[0], fields[1], fields[2], fields[3]);
    }
}
```

Fields:

- `sagaId`: links messages belonging to the same saga.
- `orderId`: order identifier.
- `type`: command/event name such as `inventory.reserve` or `payment.authorized`.
- `scenario`: simulation flag `OK`, `NO_STOCK`, or `PAYMENT_FAIL` for the **lab**, not a domain event field for production.

**Intentional limitations:** `|`-delimited strings have no escaping and omit `messageId`/schema version; they are used solely for controlled lab inputs. In real systems, use JSON/Avro/Protobuf with validation, versions, `messageId`, timestamps, causation IDs, signatures/ACLs, and proper security controls.

## 12. Demo orchestrator: state machine and commands

This is an **in-memory** demo using `ConcurrentHashMap.compute` to prevent two concurrent events within **one JVM** from mutating the same saga out of order. It runs with the simulated workers in section 13, but **does not survive restarts, crashes, or multiple instances**. In sections 15–17, we replace this with a database + transactional outbox/inbox for production.

Create `OrderSagaCoordinator.java`:

```java
package example.saga;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderSagaCoordinator {

    enum State {
        AWAIT_INVENTORY,
        AWAIT_PAYMENT,
        RELEASING_INVENTORY,
        COMPLETED,
        CANCELLED
    }

    private final RabbitTemplate template;
    private final ConcurrentHashMap<String, State> states =
            new ConcurrentHashMap<>();

    public OrderSagaCoordinator(RabbitTemplate template) {
        this.template = template;
    }

    private void sendCommand(SagaWire message) {
        template.convertAndSend(
                SagaTopology.COMMANDS,
                message.type(),
                message.encode());
    }

    public String start(String orderId, String scenario) {
        String sagaId = UUID.randomUUID().toString();
        states.put(sagaId, State.AWAIT_INVENTORY);
        sendCommand(new SagaWire(
                sagaId, orderId, "inventory.reserve", scenario));
        System.out.println("SAGA STARTED: " + sagaId);
        return sagaId;
    }

    @RabbitListener(queues = SagaTopology.ORCHESTRATOR_Q)
    public void onEvent(String body) {
        SagaWire event = SagaWire.decode(body);
        AtomicReference<SagaWire> next = new AtomicReference<>();

        states.computeIfPresent(event.sagaId(), (id, state) -> {
            switch (state) {
                case AWAIT_INVENTORY -> {
                    if ("inventory.reserved".equals(event.type())) {
                        next.set(new SagaWire(
                                id, event.orderId(),
                                "payment.authorize", event.scenario()));
                        return State.AWAIT_PAYMENT;
                    }
                    if ("inventory.rejected".equals(event.type())) {
                        return State.CANCELLED;
                    }
                }
                case AWAIT_PAYMENT -> {
                    if ("payment.authorized".equals(event.type())) {
                        return State.COMPLETED;
                    }
                    if ("payment.declined".equals(event.type())) {
                        next.set(new SagaWire(
                                id, event.orderId(),
                                "inventory.release", event.scenario()));
                        return State.RELEASING_INVENTORY;
                    }
                }
                case RELEASING_INVENTORY -> {
                    if ("inventory.released".equals(event.type())) {
                        return State.CANCELLED;
                    }
                }
                default -> { /* Duplicate event in terminal state. */ }
            }
            System.err.printf(
                    "Unexpected event saga=%s state=%s type=%s%n",
                    id, state, event.type());
            return state;
        });

        if (next.get() != null) {
            sendCommand(next.get());
        }
        System.out.printf(
                "SAGA RESULT id=%s event=%s state=%s%n",
                event.sagaId(), event.type(),
                states.get(event.sagaId()));
    }
}
```

### Strengths and gaps of the demo

- State transitions depend on **events valid for the current state**, rather than assuming global RabbitMQ delivery order.
- A `payment.declined` event only triggers the orchestrator to send `inventory.release`; it **never directly mutates stock**.
- `states.computeIfPresent` serializes updates **within one process**, but does not span multiple JVMs or preserve state across restarts.
- **Intentional dual-write bug:** the code updates state before calling `RabbitTemplate.convertAndSend`. If the process dies in between, the saga can get stuck in `AWAIT_PAYMENT` while the payment command never reached the broker.
- Publishing does not await confirms; a command could fail to route while the in-memory state still advances. Thus this code is an **illustrative exercise**, strictly unsuitable for real orders or money.
- No durable event deduplication, deadlines, or compensation for late payment events.

This is precisely why production orchestrators must persist **state + outbox** in one DB transaction and use an **inbox** for processed events.

## 13. Demo participants: Inventory and Payment are separate boundaries

Create `SagaDemoParticipants.java`. In the lab, both participants run in the same JVM to test routing, yet still consume from **two separate queues**. In production, they must be **two independent services** with separate databases and real idempotency.

```java
package example.saga;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class SagaDemoParticipants {
    private final RabbitTemplate template;

    public SagaDemoParticipants(RabbitTemplate template) {
        this.template = template;
    }

    private void emit(SagaWire event) {
        template.convertAndSend(
                SagaTopology.EVENTS,
                event.type(),
                event.encode());
    }

    @RabbitListener(queues = SagaTopology.INVENTORY_Q)
    public void inventory(String text) {
        SagaWire cmd = SagaWire.decode(text);

        switch (cmd.type()) {
            case "inventory.reserve" -> {
                boolean outOfStock = "NO_STOCK".equals(cmd.scenario());
                String result = outOfStock
                        ? "inventory.rejected"
                        : "inventory.reserved";
                emit(new SagaWire(
                        cmd.sagaId(), cmd.orderId(),
                        result, cmd.scenario()));
            }
            case "inventory.release" -> emit(new SagaWire(
                    cmd.sagaId(), cmd.orderId(),
                    "inventory.released", cmd.scenario()));
            default -> throw new IllegalArgumentException(
                    "Unknown inventory command: " + cmd.type());
        }
    }

    @RabbitListener(queues = SagaTopology.PAYMENT_Q)
    public void payment(String text) {
        SagaWire cmd = SagaWire.decode(text);
        if (!"payment.authorize".equals(cmd.type())) {
            throw new IllegalArgumentException(
                    "Unknown payment command: " + cmd.type());
        }

        String result = "PAYMENT_FAIL".equals(cmd.scenario())
                ? "payment.declined"
                : "payment.authorized";
        emit(new SagaWire(
                cmd.sagaId(), cmd.orderId(),
                result, cmd.scenario()));
    }
}
```

With `AcknowledgeMode.AUTO`, normal method completion causes the container to ACK the **command delivery**; however, the demo's event publisher uses no confirms. Even with a real local DB in the participant, a crash between DB commit and event publish could leave the orchestrator unaware of the outcome.

**Every production participant must:**

1. Receive commands carrying stable `commandId` and `sagaId`.
2. Inside a **local transaction**: deduplicate the command, check business invariants, update its own database, and write the **outcome event to its outbox**.
3. Commit the transaction before ACKing the RabbitMQ command.
4. Have an outbox relay publish events using publisher confirms/returns and controlled retries.
5. Accept duplicate commands; for the same `commandId`, return the **already-decided outcome** without repeating side effects.

For instance, Inventory should have a unique constraint on `reservation.saga_id` or an equivalent business key. Payment should pass a stable idempotency key to the PSP so authorization retries never charge/hold twice; if the provider lacks idempotency support, perform transaction lookups and reconciliation.

## 14. Running the three saga flows in the lab

Create `SagaDemoApplication.java`:

```java
package example.saga;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@SpringBootApplication
public class SagaDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(SagaDemoApplication.class, args);
    }

    @Bean
    @Profile("saga-lab")
    ApplicationRunner demo(OrderSagaCoordinator coordinator) {
        return new ApplicationRunner() {
            @Override
            public void run(ApplicationArguments args) {
                coordinator.start("ORDER-OK", "OK");
                coordinator.start("ORDER-NO-STOCK", "NO_STOCK");
                coordinator.start("ORDER-PAYMENT-FAIL", "PAYMENT_FAIL");
            }
        };
    }
}
```

Run Spring Boot with profile `saga-lab`. If Spring Boot creates `RabbitAdmin` and the account has permissions, topology is declared when the connection opens. In real deployments, provision exchanges, queues, and bindings before publishers start sending.

### Expected outcomes

| Order | Event flow | Final state |
|---|---|---|
| `ORDER-OK` | InventoryReserved → PaymentAuthorized | `COMPLETED` |
| `ORDER-NO-STOCK` | InventoryRejected | `CANCELLED` |
| `ORDER-PAYMENT-FAIL` | InventoryReserved → PaymentDeclined → InventoryReleased | `CANCELLED` after compensation |

Watch the Java logs and RabbitMQ Management UI. An order crosses multiple messages and queues without **holding any SQL transaction open** across the flow. If you restart the program, the fresh in-memory map starts empty and cannot recover old sagas—this is an **intentional** weakness of the demo, addressed by the durable design below.

## 15. Production design: Transactional outbox + inbox

This is the single most important boundary for broker-backed sagas:

> **Updating saga state and recording the decision to emit the next command must be persisted atomically in the same local database transaction.**

Calling `RabbitTemplate.convertAndSend` directly inside a DB transaction risks two failures:

1. **Publish succeeds, DB rolls back:** the participant receives a command whose saga state was never saved.
2. **DB commits, publish fails or process crashes:** the saga advanced, yet the participant never received the command.

**Transactional outbox** writes the outgoing message into an `outbox_message` table in the same transaction updating domain state. A separate worker publishes outbox rows to RabbitMQ and marks them sent **only after proper confirmation**. The receiving side uses an **inbox / `processed_message`** table to deduplicate.

```mermaid
sequenceDiagram
    participant R as RabbitListener / API
    participant DB as Order DB
    participant RELAY as Outbox relay
    participant MQ as RabbitMQ
    participant INV as Inventory participant
    R->>DB: BEGIN
    R->>DB: Check inbox / state / version
    R->>DB: UPDATE order_saga + INSERT outbox(command)
    R->>DB: COMMIT
    R-->>MQ: ACK inbound delivery after commit
    RELAY->>DB: Fetch PENDING outbox rows
    RELAY->>MQ: Publish command + messageId
    MQ-->>RELAY: Publisher confirm (+ return if unroutable)
    RELAY->>DB: Mark SENT after valid confirm
    MQ->>INV: Deliver command
    INV->>INV: Local transaction + inbox + result outbox
    INV-->>MQ: ACK after commit
```

**Never wrap a RabbitMQ call inside a DB transaction** and assume it forms an atomic distributed transaction. Publisher confirms are not 2PC between DB and RabbitMQ; they confirm broker acceptance of a publish without rolling back database side effects.

### Reference data schema

```sql
CREATE TABLE order_saga (
    saga_id        VARCHAR(100) PRIMARY KEY,
    order_id       VARCHAR(100) NOT NULL,
    state          VARCHAR(50) NOT NULL,
    version        BIGINT NOT NULL DEFAULT 0,
    deadline_at    TIMESTAMP WITH TIME ZONE,
    updated_at     TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE processed_message (
    consumer_name  VARCHAR(100) NOT NULL,
    message_id     VARCHAR(120) NOT NULL,
    processed_at   TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE outbox_message (
    message_id     VARCHAR(120) PRIMARY KEY,
    saga_id        VARCHAR(100) NOT NULL,
    exchange_name  VARCHAR(255) NOT NULL,
    routing_key    VARCHAR(255) NOT NULL,
    payload        TEXT NOT NULL,
    status         VARCHAR(30) NOT NULL,
    attempts       INT NOT NULL DEFAULT 0,
    created_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at   TIMESTAMP WITH TIME ZONE
);

CREATE INDEX ix_outbox_pending
    ON outbox_message(status, created_at);
```

This illustrative schema uses PostgreSQL-flavored SQL; adjust for your RDBMS. `status='PENDING'`/`SENT` tracks **delivery dispatch**, distinct from `saga.state` which tracks **business progress**.

### Transaction example handling `InventoryReserved`

The following Java snippet is **intentional pseudocode** focusing on the transaction boundary; `SagaRepository`, `InboxRepository`, and `OutboxRepository` must be implemented using JPA/JDBC and the constraints above. Do not copy this snippet expecting a runnable class out of the box:

```java
@Transactional
public void onInventoryReserved(SagaEvent event) {
    // INSERT unique (consumer_name, message_id).
    // If already present: return without emitting payment command again.
    if (!inboxRepository.recordIfNew(
            "order-saga", event.messageId())) {
        return;
    }

    // SELECT ... FOR UPDATE or optimistic locking @Version.
    Saga saga = sagaRepository.lockById(event.sagaId());
    if (saga == null) {
        throw new IllegalArgumentException("Unknown saga");
    }
    if (saga.state() != State.AWAIT_INVENTORY) {
        handleUnexpectedEvent(saga, event);
        return;
    }

    saga.moveTo(State.AWAIT_PAYMENT);
    sagaRepository.save(saga);

    Command cmd = Command.authorizePayment(
            saga.id(), saga.orderId(), event.messageId());
    outboxRepository.insert(cmd.messageId(),
            "demo.saga.commands", "payment.authorize",
            serialize(cmd), "PENDING");

    // Commit state + inbox + outbox together.
    // Do not publish to RabbitMQ inside this transaction.
}
```

**Note:** if `handleUnexpectedEvent` merely logs and returns, the inbox record may still be committed for a late event. In production, clearly distinguish which events can be ignored vs. which require **reconciliation/compensation**. For example, a late `PaymentAuthorized` arriving after cancellation may require Payment to void the authorization rather than mechanically marking it "processed, ignore."

### How must the outbox relay avoid duplicate dispatches?

A safe relay follows this loop:

```text
for each claimed PENDING outbox row:
    publish(exchange, routingKey, payload, messageId)
    wait for publisher confirm
    if confirm ACK AND no mandatory return:
        mark SENT
    else:
        leave/requeue PENDING with backoff, alert if repeated
```

In Spring AMQP, attach `CorrelationData(messageId)` to each publish and await `correlationData.getFuture()` in the relay. With `publisher-confirm-type: correlated`, `publisher-returns: true`, and `template.mandatory=true`, check **both confirm and return**.

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.connection.CorrelationData;

// Pseudocode inside an outbox relay, with template configured for confirms.
CorrelationData correlation = new CorrelationData(row.messageId());
Message message = buildPersistentMessage(row);

rabbitTemplate.send(
        row.exchangeName(),
        row.routingKey(),
        message,
        correlation);

var confirm = correlation.getFuture().get(10, TimeUnit.SECONDS);
if (!confirm.isAck() || correlation.getReturn() != null) {
    throw new IllegalStateException("Publish not confirmed or unroutable");
}

// In a separate DB transaction: mark row SENT.
outboxRepository.markSent(row.messageId());
```

**A duplicate window still exists:** the broker confirms successfully, yet the relay crashes before `markSent`; on restart, it publishes **the same message** again. This is **at-least-once** behavior; participants must deduplicate by `commandId/messageId`. In a multi-instance relay cluster, claim rows using mechanisms such as `SELECT FOR UPDATE SKIP LOCKED`, leases, or conditional status updates so workers do not fight over the same row, with lease expiration recovery.

**Never** keep network waits for broker confirms inside a long-held DB transaction holding locks. Separate claiming, broker publishing, and marking `SENT` into distinct transactions.

### Participant inbox and outcome handling

The Inventory participant should execute:

```text
BEGIN local transaction (Inventory DB)
    INSERT processed_command(command_id) UNIQUE
    IF already exists:
        use previously stored outcome / do not reserve stock twice
    ELSE:
        check available stock + create reservation
        write InventoryReserved or InventoryRejected outcome to outbox
COMMIT
ACK command delivery
```

If `commandId` was already processed while publishing its outcome previously failed, the outcome must **still sit in the outbox** or be reconstructible from durable state. If you simply "skip duplicate commands" when the outcome was lost, the saga can stall forever even though the participant finished its work.

## 16. Publisher confirms, mandatory returns, and consumer ACKs

Keep these three confirmation signals separate:

| Signal | Who emits it? | Means | Does **NOT** mean |
|---|---|---|---|
| **Publisher confirm ACK** | RabbitMQ → publisher | Broker took responsibility for publish per destination queue semantics | Inventory/Payment finished work |
| **`Basic.Return`** when `mandatory=true` | RabbitMQ → publisher | Message could not route to any queue per topology at publish time | Absence of return guarantees all intended subscribers exist |
| **Consumer ACK** | Participant/container → RabbitMQ | This delivery was settled by the consumer | Entire saga finished, or the next command was sent |
| **Business result event** | Participant → orchestrator | A local operation published its business outcome | Event processed exactly once without an inbox |

**Crucial fact:** RabbitMQ can **publisher-confirm ACK even an unroutable message**, because the exchange handled it. Therefore, use `mandatory=true` + publisher returns to catch `NO_ROUTE`. Similarly, never transition to `PAYMENT_AUTHORIZED` just because `AuthorizePayment` received a publisher confirm.

Typical Spring AMQP configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

For consumers:

- Spring AMQP's `AcknowledgeMode.AUTO` means the container ACKs after the handler/transaction returns normally.
- If the DB transaction fails, the handler must throw an exception so the container does not ACK as if everything succeeded.
- If event publishing fails after DB commit without an outbox, ACKing the command can leave the participant committed while the orchestrator never learns the outcome.
- With `AcknowledgeMode.MANUAL`, ACK/NACK accurately on the receiving channel/delivery tag; avoid ACKing before commit or double-ACKing.
- Retries/redeliveries can produce duplicates; therefore inbox and idempotency are mandatory for payments and inventory.

When using **quorum queues**, publisher confirms and quorum replication strengthen message durability. Even so, queue types and replication do not guarantee exactly-once business side effects and do not replace the saga state machine.

## 17. Compensation has its own state and is not a DLQ

A **dead-letter queue** holds messages unaccepted by consumers per RabbitMQ policy (reject, TTL, delivery limit, etc.). It is an operational tool for **isolating failed deliveries**. A **compensating transaction** is an explicit business operation, such as `ReleaseInventory`.

| Scenario | Technical action | Business action |
|---|---|---|
| Unparseable command JSON | Reject to DLQ, alert | Unknown what to compensate; investigate producer/schema |
| Inventory DB timeout | Retry with backoff, retain command to reprocess | Do not emit `InventoryRejected` without confirming out-of-stock |
| Inventory checks and finds out-of-stock | ACK command after commit + outbox `InventoryRejected` | Orchestrator cancels order |
| Payment validly declined | ACK command + `PaymentDeclined` event | Orchestrator sends `ReleaseInventory` |
| `ReleaseInventory` DB call fails | Retry/alert; message may hit DLQ after limit | Saga stays `RELEASING_INVENTORY`, not yet `COMPENSATED` |
| Payment gateway times out | Unknown status / reconciliation | Do not auto-cancel and restock if authorization might have succeeded |

**Never write a listener saying "on any exception, send `PaymentDeclined`."** `PaymentDeclined` is a **known business decision**; timeouts, broker failures, DB errors, and deserialization errors need separate technical handling paths.

### Compensation may not exactly invert the original effect

For example, `ReleaseInventory` can only free an unfulfilled reservation; if goods already shipped or were delivered, use **returns/reconciliation** rather than arbitrarily incrementing `available_stock`. For captured payments, use a refund rather than a void. Some actions like emails, SMS, or external partner notifications **cannot be undone cleanly**, so prefer running them **after confirmation** or emitting them as final saga events.

**Compensation must be idempotent:** two `ReleaseInventory` commands with the same `sagaId` must never double-increment stock. Enforce reservation state transitions: `RESERVED → RELEASED` once; if already `RELEASED`, return the same outcome.

## 18. Timeouts, uncertain outcomes, and late events

Timeouts are among the hardest failure modes in a saga:

```text
Orchestrator sends AuthorizePayment
       |
       +-- Did Payment call PSP and did PSP authorize?
       |        |
       |        +-- Yes, but outcome event never reached saga
       |        +-- No, command still waiting in queue
       |        +-- Unknown, PSP timed out after processing
       |
       +-- Orchestrator received no event before deadline
                |
                +-- Must NOT infer "PaymentDeclined"
                +-- Query status / reconcile using idempotency key
                +-- Retry safely if status confirms appropriate
                +-- Void/refund if funds were confirmed held/charged
```

Design requirements:

1. **Durable deadline** in the saga row, e.g., `deadline_at`, so schedulers survive restarts.
2. **Correlation** by `sagaId` and `commandId` to know which command is pending.
3. **Participant status query** or `ReconcilePayment` command when outcomes are uncertain.
4. **Controlled retries** with stable idempotency keys rather than creating a new payment transaction each attempt.
5. **Explicit uncertain state**, e.g., `NEEDS_RECONCILIATION`, instead of forcing everything into success/failure.
6. **Late event handling**: old events can arrive after the timeout scheduler fired or while compensation is underway.

### Classic race condition

The orchestrator observes a timeout and prepares `ReleaseInventory`. Immediately afterward, `PaymentAuthorized` arrives from Payment. With a naive state machine, ignoring the event because it is "expired" leaves Payment holding funds. Enforce **fencing/reconciliation** rules: verify the payment result, decide whether to void/refund or proceed if still valid, and persist the decision in the saga DB. If two orchestrator instances race, optimistic locking/versioning or row locks ensure one decision wins and the other rereads state.

**Never use broker TTL as the sole business clock.** TTL can dead-letter an unprocessed message, but it cannot tell whether a PSP charged a card. Domain deadlines must be stored and tracked by the orchestrator.

## 19. Concurrency, isolation, and multiple orchestrator instances

A Saga **lacks cross-database isolation**. Two sagas purchasing the last unit of stock can run simultaneously; Inventory must enforce its own locks, versions, and constraints. The orchestrator cannot prevent overselling merely by lowering queue concurrency, because other producers, instances, and flows exist.

Techniques:

| Issue | Mitigation |
|---|---|
| Two events for the same saga processed concurrently | Saga row `@Version`/optimistic locking or `SELECT ... FOR UPDATE` |
| Two orchestrators emit the same next step | Conditional state transition + unique outbox `commandId` |
| Duplicate events from RabbitMQ | Inbox unique `(consumer, messageId)` |
| Duplicate payment commands | Payment idempotency key + saved outcome |
| Two orders claiming the last stock unit | Inventory transaction with row lock/version/unique reservation |
| Saga processed after cancellation | Verify state/version; handle late results per business policy |
| Messages for same saga arrive out of order | Do not rely on global queue order; validate expected state, buffer/reconcile as needed |
| One orchestrator instance crashes | Durable state in DB + another outbox relay/consumer picks up |

In RabbitMQ, two consumers reading **the same queue** are competing consumers. If multiple instances consume a single orchestrator event queue, the broker distributes deliveries across instances; it **does not lock by `sagaId`** for the application. Use **database concurrency control** to handle events for the same saga arriving at different workers.

If strict per-aggregate ordering is needed at high throughput, partition queues or streams by `orderId/sagaId`; idempotency and state guards remain mandatory since retries and reconnects can still cause redeliveries.

## 20. Retries, DLQ, and load limits

A saga can last minutes or hours, yet the message broker should never hold a Java thread or an unACKed RabbitMQ delivery open that entire time. **Each step** is a short-lived command/event ACKed after a local transaction; workflow state resides in the database.

### Three types of retries

| Type | Who performs it? | Example |
|---|---|---|
| **Short technical retry** | Spring AMQP/Spring Retry with backoff | Transient DB connection reset |
| **Delayed retry** | Retry queue + TTL/DLX, scheduler/outbox, or delay mechanism | Payment API outage for a few minutes |
| **Business / compensation retry** | Saga state machine | `ReleaseInventory` after `PaymentDeclined`, Payment reconciliation |

Enforce **attempt caps**, deadlines, alerts, and DLQs/parking lots for permanent errors. Never run infinite `basicNack(..., requeue=true)` loops, as poison messages will spin hot. Never confuse "message entered DLQ" with "saga compensated successfully."

### Prefetch and system-wide incidents

- Excessive prefetch holds too many unACKed commands in consumer memory.
- Many sagas stuck in `RELEASING_INVENTORY` build backlogs that must not be hidden by prematurely marking `CANCELLED`.
- If Payment is down for an extended period, pause issuing new commands or trip a circuit breaker in orchestration while waiting for recovery instead of flooding the broker.
- Disk/memory alarms, queue-length policies, and broker backpressure can impact all participants; logical queue separation **does not** isolate physical resources.
- RabbitMQ quorum queues strengthen data safety at the cost of replication overhead and latency; choose according to RPO/RTO and benchmarks.

When using quorum queues with at-least-once dead-lettering, configure the broker accurately (including DLX, `dead-letter-strategy`, and required prerequisites). Never assume DLX forwarding on every queue type defaults to exactly-once.

## 21. Failure-injection lab exercises

### Baseline scenario

1. Start RabbitMQ and the Spring Boot app from sections 9–14.
2. Inspect the exchanges, three main queues, and DLQs in Management UI.
3. Run profile `saga-lab` and verify the three orders end as `COMPLETED`, `CANCELLED` (out-of-stock), and `CANCELLED` after inventory release.
4. Check consumer counts, `Ready`, `Unacked`, and logs; `inventory.release` appears only after `payment.declined`.
5. Stop the Payment listener and start a new saga: Inventory returns `reserved` while the Payment command waits in its queue; when Payment restarts, the workflow finishes.

### Controlled failure injection

| Scenario | What you observe in the demo | What production requires |
|---|---|---|
| Orchestrator dies after state update before publishing command | Saga cannot recover because state was in memory; command may be unsent | Transactional outbox |
| Payment authorizes then crashes before publishing event | Orchestrator waits forever | Payment local outbox + reconciliation |
| Publisher confirm lost on the network | Unknown whether broker received command | Outbox retry with same `commandId`; participant dedup |
| Inventory receives `inventory.release` twice | Stub demo has no DB so idempotency is untested | Reservation state + unique key |
| `payment.authorized` arrives after timeout | Demo has no timeout branch | Late-event handling, void/refund, and state reconciliation |
| Missing DLX or binding | Failed messages may not enter DLQ | Provisioning, publisher mandatory/returns, alerts |
| Multiple orchestrator instances running | Separate in-memory state maps conflict | Shared DB + version locking + inbox/outbox |
| Broker restarts mid-saga | Durable queues retain eligible messages, demo loses maps on app restart | Durable saga state, publisher confirms, consumer ACK/idempotency |

**Never run failure injection against real Payment providers or real orders.** Use PSP sandboxes, synthetic data, and clean test-environment resets.

### Broker inspection

```bash
docker exec rabbitmq-saga-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

docker exec rabbitmq-saga-lab \
  rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Do not measure saga progress solely by queue depth. With an outbox, a command can be `PENDING` in the database before appearing in RabbitMQ. Monitor **saga state**, **outbox lag**, **inbox dedup**, **broker backlogs**, and **participant state** together.

## 22. Observability, security, and operations

A saga system must answer: **Which step is order O-1001 in, who is it waiting on, which commands were sent, why did it compensate, and has compensation finished?**

| Metric / signal | What to monitor |
|---|---|
| Sagas by state | `AWAIT_INVENTORY`, `AWAIT_PAYMENT`, `RELEASING_INVENTORY`, `NEEDS_RECONCILIATION`, `COMPLETED` |
| Saga age by state | Detect stuck sagas and SLA breaches |
| Outbox `PENDING` count & oldest row age | Detect relays failing to publish |
| Retries / NACKs / mandatory returns | Detect broker/routing misconfigs or broken downstreams |
| Inbox duplicate rate | Track redelivery and resend volume |
| Compensation attempts, successes, failures | Catch orders still holding stock or funds |
| Payment reconciliation backlog | Monitor unresolved outcomes |
| RabbitMQ queue depth, Unacked, consumer count | Detect backlogs and slow consumers |
| DB optimistic lock conflicts | Detect concurrent state updates on sagas |

Logs/traces should carry `sagaId`, `orderId`, `messageId`, and `causationId`. Never put these IDs in **high-cardinality metric labels**. Across services, propagate W3C `traceparent` if supported by your observability stack.

### Boundary-scoped security

- The Inventory account can only consume Inventory's command queue and publish Inventory events.
- The Payment account can only consume Payment commands and publish Payment outcomes, over TLS with protected secrets.
- The Orchestrator account publishes commands and consumes the result queue, needing no direct access to modify Payment or Inventory databases.
- Topology provisioning should use a separate account scoped to `configure/write/read` as needed.
- Never place card numbers, CVVs, PSP access tokens, or sensitive secrets in message bodies, headers, or logs.
- In `@RabbitListener`, never implicitly trust `type`/`sagaId` from payloads; validate schema, origin, permissions, and business state.

## 23. Anti-patterns to avoid

| Anti-pattern | Why it is dangerous | Alternative |
|---|---|---|
| Orchestrator directly decrements `inventory.available` in Inventory's DB | Breaks ownership boundaries and invariants | Inventory owns its reservation API/commands |
| Calling `RabbitTemplate.convertAndSend` inside `@Transactional` expecting atomicity | Crash window between DB and broker | Transactional outbox |
| Marking Payment successful upon broker confirm of authorize command | Confirm only acknowledges publish | Wait for `PaymentAuthorized` from Payment |
| Emitting `PaymentDeclined` on any timeout | PSP may have authorized while event was lost | Reconciliation / idempotent status query |
| Triggering compensation on any listener exception | Technical errors are not business declines | Technical retries first; compensate only on clear business decisions |
| Treating DLQ as the final saga state | DLQ isolates failed deliveries, does not undo side effects | Explicit saga states `COMPENSATING/MANUAL_REVIEW` |
| Reserving stock or charging again on duplicate commands | Redeliveries and relay retries are normal | Inbox + idempotency keys |
| Sharing one queue for Inventory and Payment | Consumers steal commands meant for the other service | Dedicated queue per participant |
| Keeping saga state only in RAM | Restart wipes progress | Durable database, outbox/inbox |
| Orchestrator deciding Payment business rules | Tightly couples bounded contexts | Payment emits outcomes per its own domain rules |
| Blocking a `@RabbitListener` for an hour waiting for replies | Ties up delivery/connection/thread, prone to timeouts | Asynchronous flow: save saga state and handle events in separate callbacks |
| Marking `CANCELLED` before `ReleaseInventory` completes | Misleading state and leaked stock reservations | `CANCEL_PENDING/RELEASING_INVENTORY`, alerts, and reconciliation |

## 24. Self-check questions

1. Why can't RabbitMQ automatically roll back reserved inventory when Payment fails?
2. How does saga orchestration differ from choreography? When should each be chosen?
3. When Inventory returns `InventoryRejected`, should the orchestrator send `AuthorizePayment`?
4. How does `ReleaseInventory` differ from a local database rollback?
5. Why does `AuthorizePayment` need a fixed idempotency key across retries?
6. When an outbox relay receives a publisher confirm and crashes before `markSent`, what can happen?
7. Why are both a `processed_message` unique key and `saga.version` needed?
8. Does a publisher confirm ACK prove the PSP successfully captured payment?
9. Why is a Payment reply timeout insufficient to conclude `PaymentDeclined`?
10. When `PaymentAuthorized` arrives late after a cancellation decision, which state or action must be considered?
11. If a `ReleaseInventory` command lands in the DLQ, has the saga been compensated?
12. Do two orchestrator consumers reading the same queue preserve operation ordering per `sagaId`?
13. Why do we still need both `messageId` and `sagaId` alongside `orderId`?
14. What is the difference between SQL rollback, compensating transactions, and technical retries?
15. How should a participant be designed so it can return the processed outcome if a command is redelivered?

**Suggested answers:** (1) The broker does not own Inventory's database; (2) orchestration has central state/coordination while choreography is event-driven across participants; (3) no; (4) it is a new business transaction in the participant's DB; (5) prevents duplicate authorizations on retry; (6) duplicate publish requiring deduplication; (7) inbox blocks duplicate messages while version guards concurrent state updates; (8) no; (9) PSP outcome may be uncertain; (10) reconcile and potentially void/refund; (11) no, requires follow-up handling; (12) not guaranteed, use DB locking/state guards; (13) order is the aggregate, saga is the workflow instance, and message identifies each command/event; (14) SQL rollback acts within one transaction, compensation applies a new inverse action, and retries re-attempt transient failures; (15) persist outcome + outbox durably and return the same result keyed by `commandId`.

## 25. Summary

- **Saga orchestration** uses a coordinator managing **workflow state**, sending commands to participants and handling outcome events, rather than a distributed transaction spanning all services.
- **The orchestrator owns step ordering; Inventory/Payment own business rules and local transactions; RabbitMQ owns message transport.**
- Compensations like `ReleaseInventory` or `VoidAuthorization` are **new business transactions** that can be slow or fail and must be idempotent.
- **Never infer business outcomes from broker ACKs, publisher confirms, or timeouts.** Require valid outcome events and reconcile when uncertain.
- **Transactional outbox + inbox + idempotency + publisher confirms/returns + consumer ACK after commit** work together to avoid lost commands/outcomes and tolerate duplicates.
- Saga state must be durable, guarded by versions/concurrency control, with deadlines and compensation tracking so an instance crash does not lose progress.
- **DLQs handle delivery failures; they do not complete sagas or compensate data.** Monitor stuck sagas, compensation backlogs, outbox lag, and routing errors alongside broker queue metrics.

## References

- [AWS Prescriptive Guidance — Saga orchestration pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-orchestration.html): orchestration, local transactions, compensation, isolation, and idempotency.
- [AWS Prescriptive Guidance — Saga patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-patterns.html): comparing orchestration and choreography.
- [Microservices.io — Saga pattern](https://microservices.io/patterns/data/saga.html): saga model, coordinator, and compensating transactions.
- [Microservices.io — Transactional outbox pattern](https://microservices.io/patterns/data/transactional-outbox): dual-write problem, outbox relay, and duplicate delivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm limits, consumer ACKs, redeliveries, and data durability.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, unroutable messages, and publisher failures.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, TTL, reject, and dead-letter policies.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, publisher confirms, delivery limits, and at-least-once dead-lettering.
- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, publisher confirm futures, and returned messages.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): exchanges/queues/bindings via `Declarables` and `RabbitAdmin`.
- [Spring AMQP — Asynchronous Annotation-driven Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and listener containers.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): Spring Boot configuration for RabbitMQ AMQP 0-9-1.
