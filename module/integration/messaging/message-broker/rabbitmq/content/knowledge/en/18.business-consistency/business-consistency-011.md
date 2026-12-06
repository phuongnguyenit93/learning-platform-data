# Compensating Transactions and RabbitMQ Boundaries in Sagas

## Learning Objectives

After this lesson, you will be able to:

- Explain why local `@Transactional` transactions cannot automatically scale into a single ACID transaction spanning Order, Inventory, Payment, and Shipping when each owns a separate database.
- Describe a **saga** composed of local transactions and **compensating transactions**; distinguish business-semantic compensation from a database `ROLLBACK`, a reverse event, and “deleting a message”.
- Identify **compensatable** steps, **pivot/hard-to-reverse business commitment points**, and **non-compensatable** steps; design rules for cancellation, refunds, stock release, and manual intervention.
- Compare **choreography** (services reacting to events) with **orchestration** (a coordinator actively directing steps), understanding their pros/cons and how to combine them in RabbitMQ systems.
- Define clearly what RabbitMQ guarantees at the **message transport layer** versus what belongs to **business state machines, databases, outbox/inbox, timeouts, and compensation workflows**.
- Design message contracts carrying `sagaId`, `stepId`, `commandId`, `eventId`, `correlationId`, `causationId`, `aggregateSequence`, and schema versions.
- Implement Java/Spring AMQP examples using manual consumer acknowledgements, idempotency, transactional outbox, publisher confirms/returns, and safe retriable compensation.
- Analyze duplicates, reordering, lost ACKs, late successes, concurrent cancellations, DLQs, retries, and crash recovery in sagas; test them with controlled failure injection.

## 1. The problem: an order traverses multiple independent systems

A purchase workflow consists of:

1. **Order Service:** creates an order in `PENDING`.
2. **Inventory Service:** reserves stock for the order.
3. **Payment Service:** authorizes payment.
4. **Shipping Service:** creates a delivery request.
5. **Order Service:** updates the order to `CONFIRMED`.

Each service has its own database, its own deployment/lifecycle, and can fail independently. Suppose Inventory already reserved two items and Payment already authorized funds, yet Shipping reports an undeliverable address.

If you merely mark the Order as `FAILED` without doing anything else, the system may continue **locking stock and holding funds** even though the order will never be delivered.

A **saga** organizes multiple local transactions to achieve **eventual business consistency**, relying on forward steps and reverse handling actions whenever a step fails.

```mermaid
flowchart LR
    O["Order Service<br/>T1: Create PENDING"] --> I["Inventory Service<br/>T2: Reserve"]
    I --> P["Payment Service<br/>T3: Authorize"]
    P --> S["Shipping Service<br/>T4: Create shipment"]
    S --> D["Order Service<br/>T5: Confirm"]
    S -.->|"Shipping error"| CP["Compensate Payment<br/>Void authorization"]
    CP -.-> CI["Compensate Inventory<br/>Release reservation"]
    CI -.-> CO["Order → CANCELLED"]
```

**Core point:** RabbitMQ can transport commands and events between services, yet **it does not remember that Inventory reserved 2 items, does not know whether Payment needs a void or a refund, and cannot decide customer compensation**. Those decisions belong to domain models and saga workflows.

### 1.1. One source of truth per business record

| Service | Owned database | Local transaction | Example compensating action |
|---|---|---|---|
| Order | `orders`, `order_sagas` | Create order, transition status | Transition order to `CANCELLED`, record reason |
| Inventory | `stock`, `reservations` | Reserve stock by reservation ID | `ReleaseReservation` if still held and unconsumed |
| Payment | `payment_authorizations`, `captures` | Record payment request/transaction | Void authorization; if already captured, run refund flow |
| Shipping | `shipments` | Create booking/label | Cancel booking if carrier accepts; may incur fee |
| Notification | `messages_sent` | Record notification history | Send correction notice; **cannot “unsend” a read email** |

The entries in this table are not always perfectly symmetric. For instance, a **refund does not return money instantaneously**, may incur fees and banking delays, and follows a different contract than **voiding an uncaptured authorization**.

### 1.2. Three distinct outcome layers to track

```text
RabbitMQ layer:
  command is broker-ACKed / enqueued / delivered to a consumer

Local transaction layer:
  reservation/authorization/booking commits in the service DB

Saga layer:
  entire order completed or all side effects compensated
```

Never infer from a `publisher confirm ACK` that Payment succeeded in authorizing. Nor infer from a consumer `basicAck` that the saga is `COMPLETED`.

## 2. A saga is not a distributed ACID transaction

### 2.1. Local ACID transactions

A Spring method:

```java
@Transactional
public void reserveStock(...) {
    // UPDATE stock
    // INSERT reservation
}
```

can commit/roll back operations within the **same database/transaction manager**. If it rolls back before commit, rows typically revert to their prior state inside that database.

However, the method above **cannot** automatically roll back:

- A `Payment API` call that already received an authorization command.
- A message that RabbitMQ already routed to the Payment queue.
- A booking already accepted by a shipping partner.
- An email already dispatched outside the system.

### 2.2. Definition of a saga

Denote the local transactions:

\[
T_1 \rightarrow T_2 \rightarrow T_3 \rightarrow T_4
\]

If `T4` fails after `T1`, `T2`, and `T3` committed, the saga can run:

\[
C_3 \rightarrow C_2 \rightarrow C_1
\]

where `C_i` is the **compensating business transaction** for the side effect produced by `T_i`. Reverse order helps contain dependencies, though it is not a rigid rule: **business dependencies and concurrency** dictate the valid order.

### 2.3. Why is it called eventual consistency?

Right after Shipping reports failure:

```text
Order    = CANCELLING
Inventory= RESERVED
Payment  = AUTHORIZED
Shipping = FAILED
```

Services **temporarily observe different states**. After the saga dispatches compensation commands and every service executes:

```text
Order    = CANCELLED
Inventory= RELEASED
Payment  = VOIDED
Shipping = FAILED/CANCELLED
```

Between those two snapshots, seconds or minutes may pass, along with duplicates, retries, and failures. Never label `CANCELLING` as `CANCELLED` while compensation work remains; expose pending states clearly and assign owners when stuck.

### 2.4. Sagas do not replace all strong-consistency requirements

Sagas fit when **intermediate states and semantic compensation** are acceptable. If an invariant must hold concurrently on the same data (e.g., “non-negative stock” in one warehouse), enforce that invariant **directly inside the Inventory transaction** via conditional updates, locks, or unique constraints.

Never try to use a saga to replace DB constraints where atomicity is required:

```sql
UPDATE inventory
SET available = available - :qty
WHERE sku = :sku AND available >= :qty;
```

Check `rows_affected=1` before creating the reservation. A message broker cannot stop two concurrent Inventory consumers from overselling if the DB update lacks constraints.

## 3. Compensation is a semantic action, not `ROLLBACK`

### 3.1. Inventory example

`ReserveInventory(orderId, reservationId, qty=2)` committed. Later the saga cancels:

```text
Reserve:
  available -= 2
  reservation.status = RESERVED

Compensate:
  IF reservation.status == RESERVED:
      available += 2
      reservation.status = RELEASED
  ELSE IF already RELEASED:
      return success/idempotent
  ELSE:
      handle conflicting state per domain
```

Compensating transactions **must guard on state**. Never run unconditional `UPDATE inventory SET available=available+2` whenever a compensation message redelivers; doing so can double-credit stock.

### 3.2. Payment: void differs from refund

| Payment state | Appropriate compensating action | Risks/limits |
|---|---|---|
| Payment gateway not yet called | No external DB compensation needed | May need to cancel pending command |
| `AUTHORIZED` not yet captured | `VoidAuthorization` or expire authorization | Gateway may time out; needs reconciliation |
| `CAPTURED` | `RefundPayment` per business policy | May incur fees, refund latency, customer notice |
| `REFUNDED` | Do not refund again | Use payment/refund idempotency key |
| `CHARGEBACK` / dispute | Dedicated handling workflow | Cannot be “undone” via a RabbitMQ event |

**Never write a `reversePayment()` method assuming every state can be undone immediately in one transaction.**

### 3.3. Shipping: sometimes you cannot revert to the old state

If the warehouse handed the parcel to the carrier and the carrier scanned it, `CancelShipment` can fail. In that case the saga cannot automatically “undo” the physical world; it needs one of these paths:

- Request recall / return-to-sender.
- Create a return shipment / compensating logistics order.
- Issue conditional refund and open a handling ticket.
- Transition the saga to `MANUAL_INTERVENTION` with a clear SLA.

### 3.4. Compensation must be **idempotent** and **retriable**

A compensation command can arrive twice because:

- The publisher timed out and resent.
- The consumer committed and then lost its ACK.
- The coordinator recovered from a crash and reissued commands.
- Operators replayed an event from a DLQ.

Therefore compensation needs:

1. Stable `compensationId`/idempotency key.
2. Local transaction enforcing preconditions/status.
3. Unique constraint/log recognizing prior execution.
4. Clear result events: `RELEASED`, `ALREADY_RELEASED`, `CONFLICT`, `RETRYABLE_ERROR`.
5. Backoff and bounded retries; ultimately manual remediation.

**“Compensated” means the side effect was resolved per business contract**, not merely that a consumer received the compensation command.

### 3.5. Compensation sometimes requires something other than “doing the opposite”

| Forward step | Side effect created | Appropriate compensation |
|---|---|---|
| Reserve inventory | Stock temporarily held | Release reservation |
| Send confirmation email | Customer may have read it | Send correction notice |
| Generate shipment label | Label cost incurred | Void label if allowed, book cost |
| Capture payment | Funds transferred | Refund via dedicated workflow |
| Issue legal invoice | Fiscal record registered | Credit note / adjustment per law, **never delete record** |

This is why saga designers must collaborate with domain owners rather than letting RabbitMQ routing dictate compensation semantics.

## 4. Forward steps, pivots, and non-compensatable steps

A useful model classifies steps into:

- **Compensatable:** committed, yet has a valid reverse handler (reserve/release).
- **Pivot:** the decisive step after which reverting to the prior state is impossible or undesirable; subsequent steps must drive forward via retries to completion.
- **Retryable:** steps after the pivot that can safely retry to completion or handle exceptions by policy.

### 4.1. Example of choosing a pivot

If the business **authorizes first** and **captures when ready to ship**, you might structure:

```text
Create PENDING → Reserve inventory → Authorize payment
                                         ↓
                              Prepare shipment
                                         ↓
                     Pivot: confirm dispatch/capture
                                         ↓
                      Retry receipt & notification
```

Here the pivot choice is an **illustrative business design**, not a RabbitMQ rule. Capture/dispatch ordering and refund/void rules must obey the payment provider contract and warehouse policies.

### 4.2. Post-pivot requires changing error handling

Before the pivot, steps can be canceled/compensated. After the pivot, trying to “compensate everything” can violate regulations or prove impossible. The saga should:

- Switch to **forward recovery**: retry remaining steps, open a ticket.
- Issue **compensating business documents** rather than deleting records.
- Expose `PARTIALLY_COMPLETED`/`MANUAL_INTERVENTION` states.
- Never silently mark an Order `CANCELLED` if goods shipped and payment captured successfully.

### 4.3. Deadlines are not rollback commands

Suppose a saga has a 10-minute deadline. At minute ten, the coordinator still has not received `PaymentAuthorized`. It can transition to `CANCELLING` and emit `VoidAuthorization` if needed, yet **Payment may still succeed late**.

```text
T0  → PaymentAuthorizationRequested
T1  → Coordinator timeout → CANCELLING
T2  → VoidAuthorizationRequested
T3  → PaymentAuthorized arrives late
T4  → Coordinator must reconcile/cancel/void again
```

**A timeout only indicates no result was observed on time**; it does not prove the external operation failed. Check status/idempotency keys at the Payment Provider before compensating or marking complete.

## 5. Saga choreography: services coordinate via events

In **choreography**, each service observes one or more business events and decides its own local step. There is no single central coordinator directing all commands.

```mermaid
sequenceDiagram
    participant O as Order
    participant E as RabbitMQ exchange
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>O: Tx create PENDING + outbox
    O->>E: OrderCreated
    E-->>I: OrderCreated
    I->>I: Tx reserve + outbox
    I->>E: InventoryReserved
    E-->>P: InventoryReserved
    P->>P: Authorize + state machine
    P->>E: PaymentAuthorized
    E-->>S: PaymentAuthorized
    S->>S: Try create shipment
    S->>E: ShipmentCreationFailed
    E-->>P: ShipmentCreationFailed
    E-->>I: ShipmentCreationFailed
    P->>P: Void authorization
    I->>I: Release reservation
    P->>E: PaymentVoided
    I->>E: InventoryReleased
    E-->>O: PaymentVoided + InventoryReleased
    O->>O: Mark CANCELLED after all required compensation
```

### 5.1. Strengths

- Services process events aligned with the domains they own.
- No single coordinator application controls every step.
- Fits short flows with few branches and independent subscribers.
- Pub/sub via exchanges and per-service queues lets each service consume at its own pace.

### 5.2. Limitations

- Hard to answer “who knows whether this saga finished compensating?” without building a global view.
- Ordering among concurrent events (`PaymentVoided` and `InventoryReleased`) is hard to infer from arrival time.
- Each service must understand forward/compensation conditions, creating **semantic event coupling**.
- As steps, branches, timeouts, and manual interventions grow, flows become hard to debug.
- “No coordinator” does not mean “no saga state needed”; something must still track end-to-end outcome.

### 5.3. Never share a single pub/sub queue across multiple services

Wrong:

```text
Exchange → one shared queue shared.events → Inventory consumer and Payment consumer
```

Two consumers on the **same queue** are **competing consumers**; each message typically goes to only one of them, not both. When two services need the same event, each service must have its **own dedicated queue and bindings**.

```mermaid
flowchart LR
    E{"commerce.events<br/>topic"}
    E -->|"order.created.v1"| I[("inventory.events")]
    E -->|"order.created.v1"| P[("payment.events")]
    E -->|"order.created.v1"| A[("audit.events")]
    I --> IC["Inventory"]
    P --> PC["Payment"]
    A --> AC["Audit"]
```

**Never automatically** let Payment consume and authorize on `OrderCreated` if business rules require reserving stock first. Design an **event chain** or coordinator to enforce the dependency.

### 5.4. Choreography does not eliminate idempotency requirements

An `InventoryReserved` event may be republished due to outbox confirm timeouts or consumer redelivery. Payment must recognize `sagaId + command/eventId` as already processed, otherwise it could authorize twice.

For causally related events, use `aggregateSequence` or expected state/step checks to block **events arriving ahead of predecessors**.

## 6. Saga orchestration: a coordinator manages progress

In **orchestration**, a coordinating service maintains saga state and issues explicit **commands**. Participants execute local transactions and reply with **events/results**.

```mermaid
sequenceDiagram
    participant A as API/Order
    participant C as Saga Coordinator
    participant B as RabbitMQ
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    A->>C: StartOrder(sagaId)
    C->>C: Persist PENDING + outbox ReserveInventory
    C->>B: ReserveInventory command
    B-->>I: ReserveInventory
    I->>I: Commit reservation + outbox result
    I->>B: InventoryReserved
    B-->>C: InventoryReserved
    C->>C: Persist WAITING_PAYMENT + outbox
    C->>B: AuthorizePayment
    B-->>P: AuthorizePayment
    P->>B: PaymentAuthorized
    B-->>C: PaymentAuthorized
    C->>B: CreateShipment
    B-->>S: CreateShipment
    S->>B: ShipmentCreationFailed
    B-->>C: ShipmentCreationFailed
    C->>C: Persist COMPENSATING + outbox
    C->>B: VoidAuthorization
    B-->>P: VoidAuthorization
    P->>B: PaymentVoided
    B-->>C: PaymentVoided
    C->>B: ReleaseInventory
    B-->>I: ReleaseInventory
    I->>B: InventoryReleased
    B-->>C: InventoryReleased
    C->>C: Persist CANCELLED, audit complete
```

### 6.1. What must the coordinator manage?

At minimum:

- `sagaId` and business aggregate `orderId`.
- Current step and completion/compensation status of **each participant**.
- Command ID and expected result to recognize duplicate/late events.
- `deadline`/retry budget/next action timestamp.
- Causation/correlation, last error, and trace IDs.
- Outbox for dispatching commands after DB transactions.
- Audit trail for unrecoverable states and human owners.

### 6.2. Strengths

- Forward/compensation flows are visible in one state machine.
- Easy to distinguish `CANCELLING` from `CANCELLED` and track each compensation.
- Easy to enforce timeouts, retry budgets, manual interventions, and feature flags.
- When requirements change (e.g., adding Fraud Check before Payment), there is a clear place to adjust workflow logic.

### 6.3. Limitations

- The coordinator must be operated as a **durable, high-availability component**.
- Without a DB/outbox and recovery logic, it becomes a single point of failure.
- Risk of coupling too much domain logic into a bloated orchestrator.
- Communication remains **asynchronous and eventually consistent**: the coordinator does not make participant DB commits atomic with one another.

**A durable saga orchestrator must be able to resume from DB state**, not keep state solely in Java fields or an unpersisted cache.

### 6.4. Choosing between choreography and orchestration

| Criterion | Choreography | Orchestration |
|---|---|---|
| Short 2–3 step flows, few branches | Often simpler | Can feel configuration-heavy |
| Many branches, timeouts, compensations | Logic scatters easily | Easier holistic visibility |
| End-to-end observability | Requires building separate projections/tracing | Central state machine exists |
| Adding a participant | Bindings/event subscriptions | Coordinator needs new command/result handling |
| Coupling | Semantic coupling to events/reactions | Command contract/coordinator coupling |
| Crash recovery | Each service + global projection | Coordinator DB + outbox/reconciliation |
| Operational authority | Distributed | Single coordinator |

They can be **combined**: an orchestrator drives steps needing tight consistency, while `OrderCompleted` is published via choreography to Analytics/Notification as independent observers.

## 7. Boundaries: what RabbitMQ does and does not do in a saga

### 7.1. What RabbitMQ helps with

| RabbitMQ mechanism | Value in a saga |
|---|---|
| Exchanges/queues/bindings | Route commands/events to the right participants and coordinator |
| Publisher confirms | Tell the publisher the broker handled the publish per semantics |
| `mandatory` + `basic.return` | Detect messages unroutable to any queue |
| Durable queues + persistent messages | Reduce message loss on broker restarts under durability conditions |
| Quorum queues | Replicated queues/leader failover within quorum availability |
| Consumer manual ACK | Allow ACKing after local processing commits |
| Prefetch/QoS | Cap unacked deliveries per consumer, supporting backpressure |
| DLX/DLQ | Isolate unprocessable messages or exhausted retry policies |
| TTL | Bound queue wait times / implement constrained retry delays |
| Routing keys/headers | Carry correlation/causation metadata across steps |

### 7.2. What RabbitMQ **does not do by itself**

RabbitMQ does not:

- Start/commit an ACID transaction spanning multiple databases.
- Guarantee `ReserveInventory`, `AuthorizePayment`, and `CreateShipment` all succeed or roll back together.
- Know whether to `Void` or `Refund` based on Payment state.
- Guarantee a single business side effect across publisher retries or lost consumer ACKs.
- Guarantee all participants finished processing when a publisher receives an ACK.
- Handle authorization/approval rules for canceling an invoiced or shipped order.
- Preserve DB transaction completion order just because queues enqueue FIFO.
- Build deadlines, state machines, and saga compensation logic for the app.

### 7.3. Why publisher confirms are not distributed commits

```text
Coordinator:
  basic.publish(AuthorizePayment)
     ↓
RabbitMQ publisher confirm ACK
     ↓
Payment queue received message per semantics
     ↓
Payment Service may not have consumed it yet
     ↓
Payment Service may time out / fail gateway call
     ↓
Authorization may or may not have occurred; needs result/reconcile
```

Here, publisher ACK **is not** `PaymentAuthorized`. Wait for a result carrying `sagaId`/`commandId` and reconcile local/provider state.

### 7.4. Consumer ACK does not mean “saga done” either

An Inventory consumer may commit a reservation, insert an `InventoryReserved` outbox row, and send `basicAck` for `ReserveInventory`. Yet the coordinator has not necessarily received the result: the outbox worker could be down.

So the design must include:

- Outbox publisher retries.
- Coordinator waiting for results until deadlines.
- Reconciliation/timeout strategies for lost or delayed results.
- Idempotency for duplicate commands and results.

### 7.5. A DLQ is an investigation queue, not a rollback button

If `VoidAuthorization` lands in a DLQ due to a schema mismatch, **the saga has not finished compensating**. The coordinator must keep `COMPENSATION_PENDING` or `MANUAL_INTERVENTION`, alert, and resolve the message—never assume a dead-lettered command means Payment was voided.

**Distinguish** default at-most-once dead-letter transfers from quorum queue at-least-once DLX when properly enabled; even once a DLQ receives a message, compensation workers/reconciliation are still needed.

## 8. Command/result contracts: identity, versioning, and ordering

### 8.1. A command sent to Inventory

```json
{
  "messageId": "cmd-reserve-order-9001-1",
  "messageType": "inventory.reserve.v1",
  "schemaVersion": 1,
  "sagaId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "orderId": "order-9001",
  "commandId": "cmd-reserve-a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "step": "RESERVE_INVENTORY",
  "stepVersion": 1,
  "correlationId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "causationId": "evt-order-9001-created",
  "deadlineAt": "2026-11-28T10:15:00Z",
  "payload": {
    "reservationId": "reservation-order-9001",
    "sku": "SKU-001",
    "quantity": 2
  }
}
```

### 8.2. Result emitted by the participant

```json
{
  "messageId": "evt-reserve-order-9001-ok",
  "messageType": "inventory.reserved.v1",
  "schemaVersion": 1,
  "sagaId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "orderId": "order-9001",
  "eventId": "evt-reserve-order-9001-ok",
  "commandId": "cmd-reserve-a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "step": "RESERVE_INVENTORY",
  "stepVersion": 1,
  "correlationId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "causationId": "cmd-reserve-a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "payload": {
    "reservationId": "reservation-order-9001",
    "result": "RESERVED"
  }
}
```

### 8.3. Which field solves which problem?

| Field | Issuer | Purpose |
|---|---|---|
| `sagaId` | Coordinator | Links the entire workflow |
| `orderId` | Order Service | Business aggregate, customer-state lookup |
| `commandId` | Coordinator for **one logical command** | Idempotency at participant; kept stable across resends |
| `eventId` | Participant for one logical result | Idempotency at coordinator |
| `messageId` | Producer | Message copy tracing, can match commandId/eventId per contract |
| `correlationId` | Workflow/trace initiator | Correlates related steps |
| `causationId` | Child message producer | Identifies which command/event caused this outcome |
| `step` and `stepVersion` | Contract | Protects the state machine against late events |
| `schemaVersion` | Contract | Decodes/validates payloads per version |
| `deadlineAt` | Workflow | Determines validity / response deadline |
| `reservationId`/`paymentId` | Participant/domain | Keys business actions and corresponding compensations |

**Never use** RabbitMQ's `deliveryTag` as a saga ID or commandId; the tag is channel-scoped and resets on reconnects.

### 8.4. Command IDs must stay stable on retry

Wrong:

```text
Send AuthorizePayment cmdId=UUID-1 → timeout
Retry AuthorizePayment cmdId=UUID-2 → provider treats as new command
```

Correct:

```text
One logical authorization operation:
  commandId = "cmd-auth-order-9001-1"
  gatewayIdempotencyKey = "pay-auth-order-9001-1"

Retries preserve the exact same keys.
```

If business requires a **genuinely new authorization** after a prior one was voided/closed, it must receive a new commandId/generation under distinct domain rules, rather than arbitrarily reusing an old key.

### 8.5. Topic routing does not replace validation

An exchange can route `payment.authorize.v1` to the Payment queue, yet **Payment must still validate schema, identity, amount/currency, action state, deadline, and authorization** before calling the gateway. A command routed to a queue is not automatically a valid instruction.

## 9. Designing the Order saga state machine

### 9.1. Saga states

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> WAITING_INVENTORY: persist ReserveInventory command
    WAITING_INVENTORY --> WAITING_PAYMENT: InventoryReserved
    WAITING_INVENTORY --> CANCELLING: InventoryRejected / timeout
    WAITING_PAYMENT --> WAITING_SHIPPING: PaymentAuthorized
    WAITING_PAYMENT --> CANCELLING: PaymentRejected / timeout
    WAITING_SHIPPING --> COMPLETED: ShipmentCreated
    WAITING_SHIPPING --> CANCELLING: ShipmentRejected / timeout
    CANCELLING --> COMPENSATING_PAYMENT: authorization may exist
    CANCELLING --> COMPENSATING_INVENTORY: no payment effect
    COMPENSATING_PAYMENT --> COMPENSATING_INVENTORY: PaymentVoided / reconciled
    COMPENSATING_INVENTORY --> CANCELLED: InventoryReleased / no reservation
    CANCELLING --> CANCELLED: nothing to compensate
    CANCELLING --> MANUAL_INTERVENTION: unresolvable state
    COMPENSATING_PAYMENT --> MANUAL_INTERVENTION: failed/ambiguous compensation
    COMPENSATING_INVENTORY --> MANUAL_INTERVENTION: release conflict
    COMPLETED --> [*]
    CANCELLED --> [*]
    MANUAL_INTERVENTION --> CANCELLING: approved repair/reconciliation
```

**Never mechanically** treat every timeout branch as a known failure. Before concluding “no side effect”, the coordinator must query the participant/provider by `commandId` or run compensation covering **late success** cases.

### 9.2. Each step needs independent sub-state

| Step | Local outcome | Compensation status | Evidence |
|---|---|---|---|
| ReserveInventory | `UNKNOWN / RESERVED / REJECTED` | `NONE / RELEASE_PENDING / RELEASED / BLOCKED` | Reservation row/id |
| AuthorizePayment | `UNKNOWN / AUTHORIZED / DECLINED` | `NONE / VOID_PENDING / VOIDED / REFUND_PENDING / BLOCKED` | Gateway transaction/idempotency key |
| CreateShipment | `UNKNOWN / CREATED / FAILED` | `NONE / CANCEL_PENDING / CANCELLED / BLOCKED` | Carrier booking ID |
| ConfirmOrder | `PENDING / CONFIRMED / CANCELLED` | Domain-defined | Order row/version |

**A single `FAILED` state is insufficient**: it hides whether funds remain authorized, inventory stays locked, or a shipment label was generated.

### 9.3. Terminal states must be meaningful

- `COMPLETED`: required steps achieved their business outcomes with no pending commands or compensations affecting validity.
- `CANCELLED`: the order cannot/will not proceed, and all needed side effects **have been fully resolved or explicitly accepted under contract**.
- `MANUAL_INTERVENTION`: cannot close automatically; requires human/external verification.

Never flip a saga to `CANCELLED` merely because three compensation commands were **published**. Wait for participant results or reconcile against business sources of truth.

### 9.4. Transition tables must guard against late/duplicate events

| Current saga | Incoming event | Handling |
|---|---|---|
| `WAITING_INVENTORY` | `InventoryReserved` matching command | Persist result, emit `AuthorizePayment` |
| `WAITING_PAYMENT` | `PaymentAuthorized` matching command | Persist result, emit `CreateShipment` |
| `WAITING_SHIPPING` | `ShipmentCreated` matching command | Transition `COMPLETED` per contract |
| `CANCELLING` | Late `PaymentAuthorized` | Record authorization and **ensure void/refund** |
| `COMPENSATING_PAYMENT` | `PaymentVoided` matching command | Advance to release inventory |
| `CANCELLED` | Stale `InventoryReserved` arrives again | Do not reopen order; reconcile whether reservation exists |
| `COMPLETED` | Duplicate `ShipmentCreated` | Ignore duplicate after validation |
| Any | Unknown `sagaId` or bad schema | Do not transition; quarantine/alert |
| Any | Repeated `eventId` | Inbox dedup inside DB transaction |

### 9.5. Late success events must never be ignored unconditionally

Suppose the coordinator times out Payment and sends `VoidAuthorization`. Then `PaymentAuthorized` arrives **after** the coordinator already entered `CANCELLING`.

If the coordinator simply ignores it because state is no longer `WAITING_PAYMENT`, Payment might hold an unvoided authorization. Safe handling:

1. Record the “late success” result along with `commandId`.
2. Reconcile Payment status/gateway key against compensation state.
3. If an authorization exists and is unvoided, ensure an idempotent **void command** is emitted/pending.
4. If the void ran before authorization and the provider rejected it as absent, **re-reconcile** after the late success.
5. Close the saga only once local effects are settled.

## 10. Key race conditions

### 10.1. Late payment result

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant B as RabbitMQ
    participant P as Payment
    C->>B: AuthorizePayment(cmd-1)
    B-->>P: AuthorizePayment
    P->>P: Gateway accepts, local result pending
    Note over C: Deadline elapsed, result unseen
    C->>C: Persist CANCELLING
    C->>B: VoidAuthorization(cmd-1)
    B-->>P: VoidAuthorization
    P->>P: Reconcile provider state / void
    P->>B: PaymentVoided
    B-->>C: PaymentVoided
    P->>B: PaymentAuthorized (late/result retry)
    B-->>C: PaymentAuthorized
    C->>C: Do not reopen order; verify void outcome
```

The `PaymentVoided` then `PaymentAuthorized` order in the diagram is **one observable sequence**, not implying all gateways allow voiding before authorization completes. Participants must normalize final state using **provider status/idempotency**.

### 10.2. Duplicate compensation commands

```text
Coordinator:
  Publish ReleaseInventory(commandId=release-order-9001)
  Confirm ACK lost → retry same commandId

Inventory:
  First command: RESERVED → RELEASED, commit + outbox
  Second command: sees RELEASED, returns ALREADY_RELEASED
```

Thanks to transactions and unique reservation IDs, Inventory does not increment available stock a second time.

### 10.3. Same `orderId` processed by two consumers

A RabbitMQ queue with two consumers at `prefetch=1` can still process two messages **concurrently**, causing DB transactions to commit out of order. Never treat `prefetch=1` as a guarantee that “only one transaction runs across the entire queue”.

Solutions:

- Use row locking or optimistic versioning in the DB to enforce state transitions.
- For strict per-order ordering, partition by `orderId` and process sequentially with single active consumers.
- Regardless of topology, participants must still check expected state/version and detect duplicates/gaps.

### 10.4. Compensation canceled because the order already completed?

An `OrderCancelled` event must not make Inventory release goods **already picked/shipped** if the reservation status already reached `CONSUMED`. Enforce state-based rules:

```text
RESERVED → RELEASED : valid
RELEASED → RELEASED : idempotent no-op
CONSUMED → RELEASED : do not auto-release, requires return/reconciliation
```

The saga should transition to `BLOCKED`/`MANUAL_INTERVENTION` rather than blindly adding stock back from an expired command.

### 10.5. Lost `PaymentAuthorized` event even though payment succeeded

If Payment Service commits the local result without safely publishing the outcome event, the coordinator can time out and compensate. Transactional outbox shrinks the failure window:

```text
Payment DB transaction:
  INSERT/UPDATE payment authorization state
  INSERT outbox PaymentAuthorized
COMMIT

Outbox relay:
  publish PaymentAuthorized with confirm/return checks
  mark published after confirmation
```

If the relay crashes after publishing yet before marking published, the event may be resent; the coordinator **inbox-dedupes** by `eventId`.

## 11. Two durability patterns: transactional outbox and idempotent inbox

### 11.1. Why dual-write is unsafe

Avoid:

```java
@Transactional
public void updateAndPublish() {
    jdbcTemplate.update("UPDATE orders SET status = 'PENDING' ...");
    rabbitTemplate.convertAndSend(...);
}
```

**Because** a database `@Transactional` does not enlist RabbitMQ publishing into the same ACID transaction:

- DB commits, publish fails → workflow loses the command/result.
- Publish succeeds, DB rolls back → downstream services act on nonexistent state.
- Publisher ACK is lost → unknown whether broker received it; retries create duplicates.

Instead, use a **local transaction updating business state and an outbox row**.

### 11.2. Transactional outbox

```mermaid
sequenceDiagram
    participant S as Local Service
    participant DB as Business DB
    participant O as Outbox Relay
    participant R as RabbitMQ
    S->>DB: BEGIN
    S->>DB: UPDATE business state
    S->>DB: INSERT outbox command/event
    S->>DB: COMMIT
    O->>DB: Claim pending outbox
    O->>R: Publish mandatory + confirms
    R-->>O: ACK / possible RETURN
    O->>DB: Mark SENT only after accepted
    Note over O,R: Crash after ACK before SENT → duplicate possible
```

### 11.3. Idempotent inbox

For a participant receiving commands:

```text
BEGIN local transaction
  INSERT inbox(consumer_group, command_id) with unique constraint
  IF already processed:
     find/re-emit durable result if needed; no duplicate side effect
  ELSE:
     validate state & apply local business transition
     INSERT outbox(result event)
COMMIT
basicAck(original delivery)
```

**Note**: if a duplicate command arrives while the first result event has not yet been relayed, the participant does not necessarily need to emit a fresh result immediately; the result is already sitting in the outbox awaiting retry. If the first result was sent yet the coordinator missed it, the relay can resend or reconciliation can query the participant. Ensure **“duplicate acknowledged” never leaves the saga waiting forever**.

### 11.4. Failure windows

| Failure point | Impact | Mitigation |
|---|---|---|
| Before local DB commit | No effect; delivery unacked | Redelivery/retry |
| After local commit, before consumer ACK | Message redelivered | Inbox dedup; result already in outbox |
| After outbox publish, before mark SENT | Broker may receive two copies | Stable event ID + coordinator inbox dedup |
| Publisher confirm timeout | Broker may have received it | Treat UNKNOWN, retry with same ID + idempotency |
| Coordinator commits state/outbox then crashes | Command un-published | Relay resumes from DB |
| Coordinator receives duplicate result | Could emit next command twice without state guard | Transactional inbox + expected-state CAS |

**Outbox + inbox make business side effects idempotent; they do not create exactly-once message transport.**

### 11.5. Consumer ACK rule

**ACK after DB transaction commit**, not immediately after handing a task off to an executor or in-memory queue. If a consumer ACKs early and the process crashes, the broker will not redeliver that message, and RabbitMQ DLX cannot rescue work that was already ACKed.

Commands triggering external DB-outside provider calls also need **durable pending states and provider idempotency/reconciliation**; otherwise, holding a local DB inbox lock across an HTTP timeout causes contention without achieving ACID with the provider.

## 12. Storage design for coordinator and participants

Examples use PostgreSQL to illustrate ACID boundaries. **Each real service owns its own database/schema**; the DDL below appears together for readability and **does not imply Order directly queries Inventory/Payment tables**.

### 12.1. Saga coordinator database

```sql
CREATE TABLE order_sagas (
    saga_id UUID PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL CHECK (state IN (
        'PENDING','WAITING_INVENTORY','WAITING_PAYMENT',
        'WAITING_SHIPPING','COMPLETED','CANCELLING',
        'COMPENSATING_PAYMENT','COMPENSATING_INVENTORY',
        'CANCELLED','MANUAL_INTERVENTION'
    )),
    inventory_state TEXT NOT NULL DEFAULT 'UNKNOWN',
    payment_state TEXT NOT NULL DEFAULT 'UNKNOWN',
    shipping_state TEXT NOT NULL DEFAULT 'UNKNOWN',
    reservation_id TEXT,
    payment_authorization_id TEXT,
    shipment_id TEXT,
    version BIGINT NOT NULL DEFAULT 0,
    deadline_at TIMESTAMPTZ NOT NULL,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX order_sagas_by_state
    ON order_sagas (state, deadline_at);

CREATE TABLE saga_received_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    saga_id UUID NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE saga_outbox (
    message_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    destination_exchange TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (state IN ('PENDING','IN_FLIGHT','SENT','UNKNOWN')),
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX saga_outbox_due
    ON saga_outbox (next_attempt_at, created_at)
    WHERE state IN ('PENDING','UNKNOWN');
```

**Note on `UNKNOWN`:** an outbox publish timeout does not guarantee the broker failed to receive it. The relay can retry with the **same `message_id`** after reconciliation/backoff, assuming an idempotent participant.

### 12.2. Inventory service database

```sql
CREATE TABLE stock_items (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE stock_reservations (
    reservation_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL REFERENCES stock_items(sku),
    qty INTEGER NOT NULL CHECK (qty > 0),
    state TEXT NOT NULL CHECK (
        state IN ('RESERVED','RELEASED','CONSUMED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX stock_reservation_one_per_order_sku
    ON stock_reservations (order_id, sku);

CREATE TABLE inventory_inbox (
    command_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    command_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inventory_outbox (
    event_id TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    destination_exchange TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Limitation of this illustrative DDL:** the `(order_id,sku)` index only works when each order holds at most one reservation per SKU. If business supports multiple waves, warehouses, or partial fulfillments, add `reservation_generation` or an appropriate business identity rather than dropping uniqueness arbitrarily.

### 12.3. Payment service database

Payment typically requires its own state machine:

```sql
CREATE TABLE payment_operations (
    operation_key TEXT PRIMARY KEY,
    saga_id UUID NOT NULL,
    order_id TEXT NOT NULL,
    operation_type TEXT NOT NULL CHECK (
        operation_type IN ('AUTHORIZE','VOID','CAPTURE','REFUND')
    ),
    provider_idempotency_key TEXT NOT NULL UNIQUE,
    provider_reference TEXT,
    status TEXT NOT NULL CHECK (
        status IN ('REQUESTED','IN_PROGRESS','SUCCEEDED',
                   'FAILED','UNKNOWN','NEEDS_REVIEW')
    ),
    last_error TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

A Payment operation can enter `UNKNOWN` if the provider API times out after receiving the request. Workers **must not call authorize again with a new key**; they must use the old provider idempotency key, query/reconcile status, and then emit the verified outcome.

### 12.4. Audit trail for compensation

Log per **saga step** instead of relying solely on RabbitMQ DLQs:

```sql
CREATE TABLE saga_step_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    saga_id UUID NOT NULL,
    step TEXT NOT NULL,
    command_id TEXT,
    event_id TEXT,
    action TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT,
    reason TEXT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX saga_step_history_by_saga
    ON saga_step_history (saga_id, recorded_at);
```

Example actions: `INVENTORY_RESERVE_REQUESTED`, `INVENTORY_RESERVED`, `PAYMENT_AUTHORIZE_UNKNOWN`, `COMPENSATION_STARTED`, `PAYMENT_VOIDED`, `INVENTORY_RELEASED`, `MANUAL_INTERVENTION_ASSIGNED`.

When auditability is legally required, restrict `UPDATE/DELETE` privileges, use backups, retention, and an independent log sink. **Naming a table “history” does not automatically make it immutable.**

## 13. Database-level correctness of Inventory compensation

In Inventory, `ReleaseReservation` is a **new local transaction**. To avoid double-crediting stock, lock the reservation row and guard on state.

### 13.1. Reserve path

```mermaid
flowchart TD
    C["ReserveInventory(commandId, reservationId)"] --> I{"inbox commandId processed?"}
    I -->|"Yes"| R["No new effect; result in outbox"]
    I -->|"No"| S{"ReservationId already exists?"}
    S -->|"Yes, contract matches"| R
    S -->|"Yes, conflict"| E["Conflict + alert"]
    S -->|"No"| U{"UPDATE available >= qty succeeded?"}
    U -->|"No"| N["Write InventoryRejected + outbox"]
    U -->|"Yes"| V["INSERT reservation RESERVED + outbox InventoryReserved"]
    V --> A["COMMIT then ACK delivery"]
    N --> A
```

**Verify the business contract** before deduplicating: if the same `commandId` arrives with a different payload/quantity, report a conflict/audit event rather than silently treating it as the same action.

### 13.2. Releasing reservations idempotently

PostgreSQL transaction pattern:

```sql
BEGIN;

SELECT reservation_id, sku, qty, state
FROM stock_reservations
WHERE reservation_id = :reservation_id
FOR UPDATE;

-- If state = 'RESERVED':
UPDATE stock_reservations
SET state = 'RELEASED', updated_at = now()
WHERE reservation_id = :reservation_id
  AND state = 'RESERVED';

-- Only if the update above changed exactly 1 row:
UPDATE stock_items
SET available = available + :qty
WHERE sku = :sku;

-- INSERT inventory_outbox(InventoryReleased) in same tx.
COMMIT;
```

**This pseudocode requires branching in the application**: never execute `UPDATE stock_items` if the reservation is already `RELEASED`/`CONSUMED` or does not exist. If absent, verify whether `ReserveInventory` has not arrived yet, failed, or is still running rather than falsely reporting `RELEASED` without evidence.

### 13.3. A Spring JDBC implementation

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ReleaseResult(String code, String reservationId) {}

@Service
class InventoryCompensationService {
    private final JdbcTemplate jdbc;

    InventoryCompensationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReleaseResult release(
            UUID sagaId, String commandId, String reservationId) {
        // Inbox idempotency in the same transaction.
        int first = jdbc.update(
            """
            INSERT INTO inventory_inbox(command_id, saga_id, command_type)
            VALUES (?, ?, 'RELEASE_RESERVATION')
            ON CONFLICT (command_id) DO NOTHING
            """, commandId, sagaId);

        if (first == 0) {
            // Duplicate command; prior result event resides in outbox.
            return new ReleaseResult("DUPLICATE", reservationId);
        }

        List<Row> rows = jdbc.query(
            """
            SELECT reservation_id, saga_id, sku, qty, state
            FROM stock_reservations
            WHERE reservation_id = ?
            FOR UPDATE
            """,
            (rs, n) -> new Row(
                rs.getString("reservation_id"),
                (UUID) rs.getObject("saga_id"),
                rs.getString("sku"),
                rs.getInt("qty"),
                rs.getString("state")),
            reservationId);

        if (rows.isEmpty()) {
            // Do not complete compensation when effect is uncertain.
            throw new IllegalStateException(
                "Reservation not found; reconcile before closing saga");
        }

        Row existing = rows.get(0);
        if (!existing.sagaId().equals(sagaId)) {
            throw new IllegalStateException(
                "Reservation belongs to another saga");
        }

        String result;
        if ("RESERVED".equals(existing.state())) {
            int changed = jdbc.update(
                """
                UPDATE stock_reservations
                SET state='RELEASED', updated_at=now()
                WHERE reservation_id=? AND state='RESERVED'
                """, reservationId);
            if (changed != 1) {
                throw new IllegalStateException(
                    "Concurrent reservation transition");
            }
            jdbc.update(
                "UPDATE stock_items SET available=available+? WHERE sku=?",
                existing.qty(), existing.sku());
            result = "RELEASED";
        } else if ("RELEASED".equals(existing.state())) {
            result = "ALREADY_RELEASED";
        } else {
            throw new IllegalStateException(
                "CONSUMED reservation needs separate return workflow");
        }

        String eventId = "evt-inv-release-" + commandId;
        String body = """
            {"eventId":"%s","sagaId":"%s","commandId":"%s",
             "reservationId":"%s","result":"%s","schemaVersion":1}
            """.formatted(
                eventId, sagaId, commandId, reservationId, result);

        jdbc.update(
            """
            INSERT INTO inventory_outbox(
                event_id,saga_id,destination_exchange,routing_key,payload)
            VALUES (?,?,'saga.events','inventory.release.result.v1',
                    CAST(? AS jsonb))
            ON CONFLICT (event_id) DO NOTHING
            """, eventId, sagaId, body);

        // Spring transaction COMMIT occurs when method returns through proxy.
        return new ReleaseResult(result, reservationId);
    }

    record Row(
        String reservationId, UUID sagaId, String sku, int qty,
        String state) {}
}
```

### 13.4. Limitations of the code

- This service targets the **Inventory database** using Section 12 tables; it is not a complete microservice.
- `commandId` needs full validation (matching saga, action, and payload fingerprint), not just uniqueness. In systems where clients might resend the same ID with a different body, store a command hash/inbox contract and compare.
- If `reservationId` does not exist yet because the reserve command is delayed, the code throws to avoid committing; coordinator/participant must perform **reconciliation**, never letting release fake completion.
- If `ReserveInventory` could run **after** a cancel/void command, Inventory needs a **tombstone/cancellation intent** or serialized state so it does not late-reserve stock after saga closure. Throwing alone does not fully resolve late reserves.
- `inventory_outbox` must be relayed using confirms; this method **does not publish directly to RabbitMQ**.
- Unique keys/state machines must match the domain when partial reservations or multiple warehouses exist; never copy verbatim if an order has multiple reservation generations.

### 13.5. Why releasing twice does not double-credit stock

```text
T1  release command C arrives first time
    reservation RESERVED → RELEASED
    available += qty
    outbox InventoryReleased
    COMMIT

T2  RabbitMQ redelivers command C
    INSERT inbox(command_id=C) conflicts
    returns DUPLICATE
    DOES NOT UPDATE available

T3  Another command C2 targets same reservation
    sees reservation RELEASED
    does not increment available, can report ALREADY_RELEASED
```

**Both the inbox unique key and reservation state guard matter.** The inbox protects against duplicates of the **same command**, while the state guard protects against new commands targeting an already compensated effect.

## 14. Spring AMQP — handling results in the saga coordinator

The next example illustrates **one slice of orchestration**: the coordinator receives `InventoryReserved`, writes the inbox, updates the saga, and emits `AuthorizePayment` in one PostgreSQL transaction.

### 14.1. Safe sequence in the coordinator

```text
RabbitMQ delivery InventoryReserved
    ↓
Parse + validate schema / sagaId / commandId
    ↓
BEGIN coordinator DB transaction
    INSERT inbox(eventId) UNIQUE
    SELECT saga FOR UPDATE
    Check step, commandId, current state
    Update saga state
    INSERT outbox AuthorizePayment
COMMIT
    ↓
basicAck(deliveryTag,false) on the same receiving channel
```

If a crash occurs after DB commit before ACK, the message may redeliver; the inbox prevents dispatching the next forward command twice logically.

### 14.2. Result DTO

```java
import java.util.UUID;

record InventoryReservedResult(
    String eventId,
    UUID sagaId,
    String commandId,
    String reservationId,
    String orderId,
    int schemaVersion
) {}
```

**In production**, the result must be source-authenticated and checked against `sagaId`/`commandId` for the pending step, `reservationId` contract, `sku/qty` terms, and schema version; never blindly trust arbitrary JSON claiming `InventoryReserved`.

### 14.3. Transactional coordinator service

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SagaInventoryResultService {
    private final JdbcTemplate jdbc;

    SagaInventoryResultService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public String accept(InventoryReservedResult event) {
        int first = jdbc.update(
            """
            INSERT INTO saga_received_events(
                consumer_group,event_id,saga_id)
            VALUES ('order-saga',?,?)
            ON CONFLICT (consumer_group,event_id) DO NOTHING
            """, event.eventId(), event.sagaId());

        if (first == 0) {
            return "DUPLICATE_EVENT";
        }

        List<SagaRow> rows = jdbc.query(
            """
            SELECT saga_id,order_id,state,reservation_id
            FROM order_sagas WHERE saga_id=? FOR UPDATE
            """,
            (rs, n) -> new SagaRow(
                (UUID) rs.getObject("saga_id"),
                rs.getString("order_id"),
                rs.getString("state"),
                rs.getString("reservation_id")),
            event.sagaId());

        if (rows.isEmpty()) {
            throw new IllegalStateException(
                "Unknown saga: reconcile/quarantine event");
        }
        SagaRow saga = rows.get(0);
        if (!saga.orderId().equals(event.orderId())) {
            throw new IllegalArgumentException(
                "Result belongs to different order");
        }
        String expectedCmd =
                "cmd-reserve-" + event.sagaId();
        if (!expectedCmd.equals(event.commandId())) {
            throw new IllegalArgumentException(
                "Unexpected Inventory commandId");
        }

        if ("WAITING_INVENTORY".equals(saga.state())) {
            jdbc.update(
                """
                UPDATE order_sagas
                SET state='WAITING_PAYMENT',
                    inventory_state='RESERVED',
                    reservation_id=?,
                    version=version+1,
                    updated_at=now()
                WHERE saga_id=?
                """, event.reservationId(), event.sagaId());

            String commandId = "cmd-auth-" + event.sagaId();
            String payload = """
                {"messageType":"payment.authorize.v1",
                 "schemaVersion":1,
                 "commandId":"%s","sagaId":"%s",
                 "orderId":"%s","paymentOperationKey":"auth-%s"}
                """.formatted(
                    commandId,event.sagaId(),
                    event.orderId(),event.sagaId());

            jdbc.update(
                """
                INSERT INTO saga_outbox(
                    message_id,saga_id,destination_exchange,
                    routing_key,payload)
                VALUES (?,?,'saga.commands',
                        'payment.authorize.v1',CAST(? AS jsonb))
                ON CONFLICT (message_id) DO NOTHING
                """, commandId,event.sagaId(),payload);

            return "ADVANCED_TO_PAYMENT";
        }

        if ("CANCELLING".equals(saga.state())
                || "COMPENSATING_INVENTORY".equals(saga.state())
                || "COMPENSATING_PAYMENT".equals(saga.state())
                || "CANCELLED".equals(saga.state())) {

            // Late reservation: do not reopen workflow as successful.
            // If already terminal CANCELLED, open remediation case
            // before acknowledging full compensation.
            jdbc.update(
                """
                UPDATE order_sagas
                SET state=CASE WHEN state='CANCELLED'
                               THEN 'MANUAL_INTERVENTION'
                               ELSE state END,
                    inventory_state='RESERVED',
                    reservation_id=?,
                    version=version+1,
                    updated_at=now()
                WHERE saga_id=?
                """, event.reservationId(),event.sagaId());

            // New compensation command stable per reservation;
            // Inventory must still stay idempotent on reservation state.
            String releaseId = "cmd-release-late-"
                    + event.sagaId() + "-" + event.reservationId();
            String payload = """
                {"messageType":"inventory.release.v1",
                 "schemaVersion":1,
                 "commandId":"%s","sagaId":"%s",
                 "orderId":"%s","reservationId":"%s"}
                """.formatted(
                    releaseId,event.sagaId(),
                    event.orderId(),event.reservationId());

            jdbc.update(
                """
                INSERT INTO saga_outbox(
                    message_id,saga_id,destination_exchange,
                    routing_key,payload)
                VALUES (?,?,'saga.commands',
                        'inventory.release.v1',CAST(? AS jsonb))
                ON CONFLICT (message_id) DO NOTHING
                """, releaseId,event.sagaId(),payload);
            return "LATE_RESERVED_REQUIRES_RELEASE";
        }

        // Event does not match expected step: do not advance
        // the saga with it; compare expected state/version.
        return "IGNORED_UNEXPECTED_STATE";
    }

    record SagaRow(
        UUID sagaId,String orderId,String state,String reservationId) {}
}
```

### 14.4. An important caveat in the late-result branch

The code above **demonstrates inbox/outbox atomicity and refusing to reopen a canceled saga**. It **is not sufficient to close a production saga** across all cases:

- If a saga is already `CANCELLED` and a valid `InventoryReserved` arrives late, the code transitions to `MANUAL_INTERVENTION` to force remediation and track release; **never preserve a terminal status as if side effects were clean**.
- If a prior `ReleaseInventory` was sent **before the reservation existed**, emitting a command with a new ID keyed by reservation can re-trigger compensation; however, you must verify results/ordering and **never close the saga** merely from inserting an outbox row. When business requires voiding payment before releasing stock, **defer release until the void result arrives** rather than running both compensations in parallel as in this simplified example.
- If an event with the same semantic result arrives under a new event ID, validate **`commandId`/step state** in addition to inbox uniqueness.
- If Inventory already emitted `InventoryReleased` yet the event was delayed, do not blindly loop release commands forever just because `inventory_state=RESERVED`.

**Key takeaway:** inserting an outbox row does not prove the participant finished compensating. Track **effect generation, pending commands/results, and state reconciliation** before closing the saga.

### 14.5. MANUAL ACK listener

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class SagaInventoryResultListener {
    private final ObjectMapper mapper;
    private final SagaInventoryResultService service;

    SagaInventoryResultListener(
            ObjectMapper mapper, SagaInventoryResultService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
        queues = "saga.coordinator.inventory-results",
        containerFactory = "sagaManualFactory")
    public void onResult(Message message, Channel channel)
            throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        InventoryReservedResult result;

        try {
            result = parse(message);
        } catch (IllegalArgumentException invalid) {
            // Quarantine/DLQ if queue has a valid DLX.
            channel.basicReject(tag,false);
            return;
        }

        // Service runs via Spring @Transactional proxy:
        // commit completes before reaching basicAck.
        service.accept(result);
        channel.basicAck(tag,false);
    }

    private InventoryReservedResult parse(Message message) {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode n;
        try {
            n = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Malformed JSON",ex);
        }
        if (n == null || !n.isObject()
                || !"inventory.reserved.v1".equals(
                    n.path("messageType").asText())
                || !n.path("eventId").isTextual()
                || !n.path("sagaId").isTextual()
                || !n.path("commandId").isTextual()
                || !n.path("reservationId").isTextual()
                || !n.path("orderId").isTextual()
                || n.path("eventId").asText().isBlank()
                || n.path("commandId").asText().isBlank()
                || n.path("reservationId").asText().isBlank()
                || n.path("orderId").asText().isBlank()
                || !n.path("schemaVersion").isIntegralNumber()
                || !n.path("schemaVersion").canConvertToInt()
                || n.path("schemaVersion").intValue()!=1) {
            throw new IllegalArgumentException("Invalid contract");
        }
        if (!n.path("eventId").asText().equals(
                message.getMessageProperties().getMessageId())) {
            throw new IllegalArgumentException(
                "AMQP messageId != eventId");
        }
        try {
            return new InventoryReservedResult(
                n.path("eventId").asText(),
                UUID.fromString(n.path("sagaId").asText()),
                n.path("commandId").asText(),
                n.path("reservationId").asText(),
                n.path("orderId").asText(),
                n.path("schemaVersion").intValue());
        } catch (IllegalArgumentException invalidId) {
            throw new IllegalArgumentException(
                "Invalid saga ID",invalidId);
        }
    }
}
```

If `service.accept` hits a transient DB error, this listener **does not ACK**. In production, configure bounded container retries/dead-lettering/recovery to avoid infinite hot redelivery loops. Never catch all exceptions and call `basicAck` inside a `finally` block.

### 14.6. Listener container factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SagaListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory sagaManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

**Spring `AcknowledgeMode.AUTO` differs from AMQP `autoAck=true`**: Spring AUTO typically ACKs upon successful listener return; MANUAL requires explicit ACK/NACK. Prefetch/concurrency only throttle deliveries and do not guarantee transactional state-machine correctness.

## 15. Outbox relay — broker confirms and returns, not dual-write

In each service, an outbox worker polls pending rows and publishes to a RabbitMQ exchange. A **Java Client** example illustrates handling **one** outbox item/confirm window at a time to simplify callback correlation.

### 15.1. Reliable publish configuration

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

class ConfirmedOutboxPublish {
    static void send(
            Channel channel,
            String exchange,
            String routingKey,
            String messageId,
            String jsonBody) throws Exception {

        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(
            (code, reason, ex, key, props, body) -> {
                returned.set(true);
                System.err.printf(
                    "UNROUTABLE msg=%s exchange=%s key=%s reason=%s%n",
                    messageId,ex,key,reason);
            });
        channel.confirmSelect();

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(messageId)
                .contentType("application/json")
                .contentEncoding("utf-8")
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            exchange,routingKey,true,props,
            jsonBody.getBytes(StandardCharsets.UTF_8));

        // Only a single outstanding publish on this channel.
        channel.waitForConfirmsOrDie(10_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "Message not routed to any queue");
        }
    }
}
```

**Usage constraint:** use a dedicated publisher channel per sequential unit of work, or manage listeners/correlation properly if reusing channels. When publishing multiple messages concurrently, a shared `AtomicBoolean returned` is **insufficient** to map returns/confirms to the right message; use `publish sequence number`/correlation IDs and thread-safe callback correlation.

### 15.2. Claiming outbox rows without holding DB transactions over the network

PostgreSQL pattern for **one relay worker** claiming an item:

```sql
WITH picked AS (
    SELECT message_id
    FROM saga_outbox
    WHERE (
       state IN ('PENDING','UNKNOWN')
       AND next_attempt_at <= now()
    ) OR (
       state = 'IN_FLIGHT'
       AND lease_until < now()
    )
    ORDER BY created_at, message_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE saga_outbox o
SET state='IN_FLIGHT',
    attempts=attempts+1,
    lease_until=now()+interval '2 minutes'
FROM picked
WHERE o.message_id = picked.message_id
RETURNING o.message_id,o.destination_exchange,
          o.routing_key,o.payload,o.attempts;
```

**This claim pattern is a starting point, not a complete implementation.** You still need transactions, security, retry budgets, `attempts` limit handling, and **fencing/lease ownership** in case Worker A's lease expires while it is still publishing as Worker B reclaims the row.

### 15.3. When publishing succeeds

```sql
UPDATE saga_outbox
SET state='SENT',
    confirmed_at=now(),
    lease_until=NULL
WHERE message_id = :message_id
  AND state='IN_FLIGHT';
```

Mark `SENT` only after broker **confirm ACK** and no mandatory return (with verified topology). `SENT` does not mean `participant DONE`.

### 15.4. When publishing fails or times out

```sql
UPDATE saga_outbox
SET state='UNKNOWN',
    lease_until=NULL,
    next_attempt_at = now() + interval '15 seconds'
WHERE message_id = :message_id
  AND state='IN_FLIGHT';
```

When the outcome is `UNKNOWN`, the relay may **retry the same messageId/commandId** under a verified policy with an idempotent receiver. Never mint a new ID or call a provider with a fresh idempotency key merely because outbox publishing was slow.

If downstream strictly forbids duplicates yet is non-idempotent, use **reconciliation/approval** instead of auto-retry; RabbitMQ does not provide exactly-once business effects.

### 15.5. Unavoidable reality: duplicates

```text
Outbox relay publishes cmd-1
  ↓
RabbitMQ confirm ACK
  ↓
Relay crashes before UPDATE saga_outbox state='SENT'
  ↓
Lease expires, new relay claims cmd-1
  ↓
Publishes cmd-1 again
  ↓
Inventory inbox unique(command_id=cmd-1) blocks duplicate effect
```

This is why **outbox relay and inbox idempotency must be designed together**, never treating either piece alone as sufficient for exactly-once behavior.

## 16. Payment gateway: the most dangerous boundary in a saga

With payment gateways, HTTP APIs do not enlist in Payment Service's ACID transaction; timing out after sending a request leaves it unclear whether the provider executed it.

### 16.1. Safe interaction pattern

```mermaid
flowchart TD
    C["AuthorizePayment(commandId)"] --> I{"Existing payment operation?"}
    I -->|"Yes, SUCCEEDED"| OK["Return saved result; do not re-call"]
    I -->|"Yes, UNKNOWN"| REC["Query/reconcile provider by idempotency key"]
    I -->|"No"| P["Tx INSERT operation REQUESTED + COMMIT"]
    P --> H["HTTP authorize with same idempotency key"]
    H --> R{"Provider outcome"}
    R -->|"SUCCESS"| DB["Tx mark SUCCEEDED + outbox PaymentAuthorized"]
    R -->|"Confirmed DECLINED"| N["Tx mark FAILED + outbox PaymentDeclined"]
    R -->|"Timeout/unclear"| U["Tx mark UNKNOWN + retry reconciliation"]
    REC --> R
```

### 16.2. Keep HTTP calls outside long DB transactions

Wrong:

```text
BEGIN database transaction
  SELECT payment row FOR UPDATE
  call provider HTTP for 30 seconds
  UPDATE row
COMMIT
```

This holds locks far too long and **still creates no atomicity** with the provider. Instead:

1. Commit durable operation intent and idempotency key.
2. Call the provider with the invariant key.
3. Commit outcome + outbox event in a separate transaction.
4. On timeout, query the provider / reconcile until evidence is conclusive.
5. Past deadline, compensate based on **verified** state, never guesses.

### 16.3. Voiding an authorization is not refunding a capture

Depending on provider status:

- `AUTHORIZED` uncaptured: `VOID` if supported by provider.
- `CAPTURED`: likely requires creating a `REFUND` (with SLA/fees).
- `VOIDED`: duplicate void commands must be no-op/idempotent.
- `UNKNOWN`: **never issue a blind refund** before knowing whether capture happened.

Provider-specific idempotency keys, key lifetimes, and status query APIs must follow the gateway contract, not assumptions from RabbitMQ docs.

### 16.4. Unrecoverable failures

If the provider refuses a void because settlement occurred, or verification data is insufficient, transition the saga to `MANUAL_INTERVENTION`/`REFUND_PENDING` with an owner, deadline, and audit trail. Never treat a command's `basicAck` as “money refunded”.

## 17. RabbitMQ topology for sagas: commands, results, and DLQ

A clean topology separates:

- **Commands:** one participant owns a specific action, e.g., `inventory.reserve.v1`.
- **Results/events:** coordinator and observers receive local outcomes, e.g., `inventory.reserved.v1`.
- **Parking:** contract errors / exhausted retries needing investigation; never mix with normal event streams.

```mermaid
flowchart LR
    C["Order Saga Coordinator"] --> CE{"saga.commands<br/>topic"}
    CE -->|"inventory.*.v1"| IQ[("inventory.commands")]
    CE -->|"payment.*.v1"| PQ[("payment.commands")]
    CE -->|"shipping.*.v1"| SQ[("shipping.commands")]
    IQ --> I["Inventory"]
    PQ --> P["Payment"]
    SQ --> S["Shipping"]
    I --> EE{"saga.events<br/>topic"}
    P --> EE
    S --> EE
    EE --> RQ[("saga.coordinator.results")]
    RQ --> C
    IQ -->|"dead letter"| DLX{"saga.dlx"}
    PQ -->|"dead letter"| DLX
    SQ -->|"dead letter"| DLX
    RQ -->|"dead letter"| DLX
    DLX --> PARK[("saga.parking")]
```

### 17.1. Spring AMQP Declarables sample

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SagaRabbitTopology {
    @Bean
    Declarables sagaTopology() {
        TopicExchange commands =
            new TopicExchange("saga.commands",true,false);
        TopicExchange events =
            new TopicExchange("saga.events",true,false);
        DirectExchange dead =
            new DirectExchange("saga.dlx",true,false);

        Queue inventory = QueueBuilder
            .durable("saga.inventory.commands")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("inventory.invalid")
            .build();
        Queue payment = QueueBuilder
            .durable("saga.payment.commands")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("payment.invalid")
            .build();
        Queue shipping = QueueBuilder
            .durable("saga.shipping.commands")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("shipping.invalid")
            .build();
        Queue inventoryResults = QueueBuilder
            .durable("saga.coordinator.inventory-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue compensationResults = QueueBuilder
            .durable("saga.coordinator.compensation-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue paymentResults = QueueBuilder
            .durable("saga.coordinator.payment-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue shippingResults = QueueBuilder
            .durable("saga.coordinator.shipping-results")
            .deadLetterExchange("saga.dlx")
            .deadLetterRoutingKey("coordinator.invalid")
            .build();
        Queue parking = QueueBuilder
            .durable("saga.parking")
            .build();

        return new Declarables(
            commands,events,dead,
            inventory,payment,shipping,
            inventoryResults,compensationResults,
            paymentResults,shippingResults,parking,
            BindingBuilder.bind(inventory)
                .to(commands).with("inventory.*.v1"),
            BindingBuilder.bind(payment)
                .to(commands).with("payment.*.v1"),
            BindingBuilder.bind(shipping)
                .to(commands).with("shipping.*.v1"),
            BindingBuilder.bind(inventoryResults)
                .to(events).with("inventory.reserved.v1"),
            BindingBuilder.bind(compensationResults)
                .to(events).with("inventory.release.result.v1"),
            BindingBuilder.bind(paymentResults)
                .to(events).with("payment.*.v1"),
            BindingBuilder.bind(shippingResults)
                .to(events).with("shipping.*.v1"),
            BindingBuilder.bind(parking)
                .to(dead).with("inventory.invalid"),
            BindingBuilder.bind(parking)
                .to(dead).with("payment.invalid"),
            BindingBuilder.bind(parking)
                .to(dead).with("shipping.invalid"),
            BindingBuilder.bind(parking)
                .to(dead).with("coordinator.invalid")
        );
    }
}
```

**Note:** `saga.coordinator.inventory-results` binds only `inventory.reserved.v1`, matching the Section 14 listener. `inventory.release.result.v1` routes separately to `compensation-results`; Payment/Shipping also have dedicated result queues. These queues need **corresponding listeners/state handlers** before running a production saga; the lesson snippets do not implement all of them. Never point a listener that only expects `InventoryReserved` at `PaymentAuthorized`, `InventoryReleased`, or `ShipmentCreated`, or it will wrongly reject valid messages.

### 17.2. Why not use a shared queue for all commands?

If Inventory, Payment, and Shipping share one `saga.commands` queue with competing consumers, `AuthorizePayment` could be delivered to Inventory, violating domain routing. Each participant owns a **dedicated command queue**, and exchange bindings guarantee targeting.

### 17.3. Policies vs. queue arguments

`QueueBuilder.deadLetterExchange` sets optional arguments at queue declaration time. In production, RabbitMQ generally recommends configuring DLX via **policies** so changes do not require redeclaring queues with incompatible arguments.

Hardcoded x-arguments can override user policies. Never delete and recreate a live production queue holding data just to change its DLX.

### 17.4. Quorum queues and dead-letter guarantees

For critical commands/compensations, consider **quorum source queues** with suitable policies. Keep in mind:

- Quorum queues **dead-letter at-most-once by default**, not guaranteeing safe transfer to the DLQ.
- **At-least-once dead-lettering** on quorum sources requires prerequisites such as `dead-letter-strategy=at-least-once` and `overflow=reject-publish`, plus DLX/target/broker support.
- When the target rejects or cannot accept, the source may hold messages pending, causing disk/backpressure; duplicates at the target can still occur.
- **A compensation command sitting in a DLQ has not executed.** Sagas must still have alerts, owners, and actual compensation results.

Never claim “using quorum guarantees payment was voided” — quorum helps durability/delivery under specific conditions only.

### 17.5. Credentials configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

With `RabbitTemplate`, `CorrelationData` links publisher confirms to message IDs. If you use a custom Java Client outbox relay, confirmed/mandatory semantics must be wired into that relay directly. Never treat this YAML as solving business transaction boundaries.

## 18. Timeout scheduler, compensation retries, and recovery

The saga coordinator must also handle cases where **no result ever arrives**. Deadlines/timers must not live solely in memory; after a restart, the coordinator still needs to detect overdue sagas.

### 18.1. Durable timeout scan

For example, the coordinator stores `deadline_at`. A worker scans:

```sql
SELECT saga_id, order_id, state, deadline_at
FROM order_sagas
WHERE state IN (
    'WAITING_INVENTORY','WAITING_PAYMENT','WAITING_SHIPPING',
    'COMPENSATING_PAYMENT','COMPENSATING_INVENTORY')
  AND deadline_at <= now()
ORDER BY deadline_at
LIMIT 100
FOR UPDATE SKIP LOCKED;
```

**Run inside a DB transaction** to claim/guard state; never hold row locks while publishing or making provider network calls.

### 18.2. Conditional timeout decision

When a scan finds `WAITING_PAYMENT` past deadline:

1. Lock the saga row, verify state and version have not changed.
2. Append `PAYMENT_RESULT_TIMEOUT` to step history.
3. Transition to `CANCELLING`/`PAYMENT_OUTCOME_UNKNOWN`, never assuming `DECLINED`.
4. Persist a durable outbox command `QueryPaymentStatus` or idempotent `VoidAuthorization` **per Payment contract**, avoiding “blind refunds”.
5. Commit, then outbox relay publishes.
6. When the query/void result returns, advance compensation.
7. If ambiguity persists past limits, escalate to `MANUAL_INTERVENTION` and page the owner.

### 18.3. Race between timer and result event

```text
Thread A: timeout worker sees WAITING_PAYMENT
Thread B: message listener receives PaymentAuthorized
```

Both workers must coordinate using **row locks** or optimistic versioning:

```sql
UPDATE order_sagas
SET state='CANCELLING',
    version=version+1,
    updated_at=now()
WHERE saga_id=:id
  AND state='WAITING_PAYMENT'
  AND version=:expected_version;
```

If `rows_affected=0`, re-read current state and decide next steps rather than overwriting the other worker's update. Both paths must enforce late-result/compensation semantics.

### 18.4. Compensation retries need backoff

Example policy:

| Attempt | Delay | Action |
|---|---:|---|
| 1 | Immediately upon compensation decision | Send command with stable idempotency key |
| 2 | 5 seconds + jitter | Check status, retry if transient |
| 3 | 30 seconds + jitter | Controlled retry |
| 4 | 2 minutes + jitter | Retry + alert if breaching SLA |
| 5 | By business deadline | Escalate/`MANUAL_INTERVENTION` |

These figures are **illustrative only**, not universal defaults. For payment providers, respect provider retry/rate limits and avoid generating fresh operations with new idempotency keys.

### 18.5. Using DLX/TTL for bounded delayed retries

One topology:

```text
Compensation queue
    │ transient error + within retry budget
    ↓
Retry delay queue (TTL)
    │ expired, broker DLX
    ↓
Compensation queue
    │ exhausted attempts / poison message
    ↓
Parking DLQ + alert
```

However, TTL/DLX **is not a precise scheduler**; expired messages can lag behind head-of-line/queue semantics. Keep retry state tracking inside the **database/application**, not solely in `x-death.count`.

For payment/fulfillment compensations, consider DB `next_attempt_at` + outbox scheduling instead of complex TTL loops; let the broker handle transport and the database own workflow state.

### 18.6. Recovering the coordinator after restart

After a crash, the coordinator should:

- Reload non-terminal sagas and step states from the DB.
- Run outbox relays for unconfirmed commands/results.
- Scan overdue deadlines and compensation retry schedules.
- Reconcile pending payment/shipping operations whose outcome is `UNKNOWN`.
- Query participants by `commandId`/business key when result events go missing.
- Never arbitrarily mint a new command ID when prior status is uncertain.
- Log audit records and metrics for every recovery action.

**An in-memory queue or unpersisted `CompletableFuture` is not a reliable store for saga state across process restarts.**

## 19. End-to-end saga observability and compensation auditing

### 19.1. Trace identifiers

A transaction flow should preserve:

```json
{
  "sagaId": "saga-order-9001",
  "orderId": "order-9001",
  "step": "COMPENSATE_PAYMENT",
  "commandId": "cmd-void-saga-order-9001",
  "eventId": "evt-payment-voided-9001",
  "causationId": "evt-shipment-failed-9001",
  "correlationId": "saga-order-9001",
  "outcome": "VOIDED",
  "workflowState": "COMPENSATING_INVENTORY",
  "at": "2026-11-28T10:20:00Z"
}
```

This is an **illustrative application log**, not fields RabbitMQ generates automatically. Trace logs must omit payment secrets and unnecessary PII outside controlled scopes.

### 19.2. Meaningful metrics

| Metric | Purpose |
|---|---|
| `saga_started_total` | New workflows started |
| `saga_completed_total` | Business completion rate |
| `saga_cancelled_total` | Workflows closed after compensation |
| `saga_manual_intervention_total` | Cases unable to resolve automatically |
| `saga_compensation_pending_age_seconds` | Detects stuck compensations |
| `saga_step_latency_seconds` | Identifies slow steps/participants |
| `saga_late_results_total` | Measures successes arriving after timeout/cancel |
| `saga_duplicate_commands_total` | Measures resends/lost ACKs |
| `outbox_pending/unknown_count` | Spots outbox publish issues |
| `inbox_conflict_total` | Duplicate ID with differing payload or state conflict |
| `rabbitmq_messages_ready/unacked` | Queue and consumer load |
| `dlq_compensation_messages` | Compensation commands awaiting triage |
| `payment_provider_unknown_age` | Alerts on unresolved authorization/refund state |

Metric names are **instrumentation suggestions**, not all provided out of the box by RabbitMQ exporters. Never put `sagaId` or `orderId` into Prometheus labels due to high cardinality; query specific IDs via traces, logs, and DB records.

### 19.3. What dashboards help on-call engineers?

A saga dashboard should answer:

1. How many sagas are in `COMPLETED`, `CANCELLING`, `COMPENSATING_*`, `MANUAL_INTERVENTION`?
2. Which sagas are past deadline, and **which step still holds uncompensated side effects**?
3. How many `PaymentAuthorize UNKNOWN` operations remain unreconciled with the provider?
4. Which outbox relays have UNKNOWN/NACKs/returns, or missing queue bindings?
5. What is sitting in the compensation DLQ, its max age, and who owns triage?
6. Did duplicates/late results spike after a reconnect or failover?

Never monitor only “all RabbitMQ queues are empty”: empty queues can happen because a worker ACKed prior to DB commit, not because every saga finished cleanly.

### 19.4. Auditing must bridge business state and transport

Good records let you correlate:

```text
Saga state history
    ↕ sagaId / step / commandId
Outbox publish attempt + confirm/return
    ↕ messageId / routingKey
RabbitMQ delivery / redelivery / DLQ
    ↕ eventId / causationId
Participant inbox + local transaction
    ↕ reservationId / paymentOperationKey
Provider/carrier reconciliation outcome
```

`x-death` headers show why a message was dead-lettered, **not** full audit evidence of who approved a void/refund, who confirmed settlement, or whether quantities compensated match.

### 19.5. Runbook for stuck compensations

If a Payment void does not finish:

- Look up `sagaId` and `paymentOperationKey`/provider reference.
- Verify with the gateway whether an authorization/capture exists.
- Cross-check whether `VoidAuthorization` was published/ACKed at the broker and recorded in Payment inbox/outbox.
- Identify error class: transient, invalid contract, auth error, or settlement conflict.
- Keep the saga in `COMPENSATING_PAYMENT`/`MANUAL_INTERVENTION`; **never** force-mark `CANCELLED`.
- If repair/replay is required, use **approved requests, attempt IDs, stable business idempotency keys, and audit logs**.
- Once the provider confirms void/refund, emit an idempotent result event or let operators reconcile state through controlled workflows.

## 20. Command security, permissions, and compensation authorization

Commands such as `RefundPayment`, `VoidAuthorization`, and `ReleaseInventory` move money and inventory. Just because a service can publish a RabbitMQ message **does not mean it holds business authority** to execute that action.

### 20.1. Two layers of access control

**Broker layer:**

- Coordinator only holds write permission to `saga.commands` per configuration.
- Inventory/Payment/Shipping only hold read access to their own command queues and write access to event exchanges.
- Separate DLQ reader/replay tools from regular consumers, restricting sensitive data reads.
- Restrict configure/policy/queue deletion to infrastructure owners rather than granting `administrator` to every app.
- Enforce TLS, secrets managers, and credential rotation in production.

**Business layer:**

- Participants verify commands belong to a valid `sagaId`/`orderId`.
- Payment verifies amount/currency/provider operation key and authorization/capture status before voiding/refunding.
- Inventory verifies the reservation truly belongs to the saga and is in a releasable state.
- Shipping checks carrier cancellation policy/status.
- All compensations capture audit metadata, correlation, and idempotency.

### 20.2. A message is not a capability token

A JSON payload:

```json
{
  "messageType": "payment.refund.v1",
  "sagaId": "a393748d-1c72-4ef2-96d3-49af113ac0fe",
  "orderId": "order-9001",
  "amountMinor": 10000000,
  "currency": "VND",
  "commandId": "cmd-refund-9001"
}
```

does not by itself prove the sender is authorized to refund 10,000,000 minor units under the provider contract. Payment must verify invoice/payment status, refundable cap, prior refunds, approval policy, and provider state. High-assurance systems may additionally require **authenticated producer identities, message signatures, or service-to-service authorization**.

### 20.3. Data minimization and auditing

Avoid embedding card numbers, secret API keys, auth tokens, or excessive PII in event bodies/headers. When referencing payments:

- Send authorized `paymentOperationKey`/provider references instead of card data.
- Redact logs and alerts.
- Set DLQ and audit retention policies.
- Never allow DLQ replay tools to bypass schema/security validation.

### 20.4. Compensation replay authorization

Replaying `VoidAuthorization` from a DLQ may be safe if idempotency and provider status are checked. Replaying `RefundPayment`, however, can create duplicate refunds if the earlier attempt succeeded while the result event dropped.

Therefore a replay tool must:

1. Locate the exact saga/operation/command ID.
2. Reconcile against Payment DB and the provider.
3. Require approval when financially impactful or mandated by domain policy.
4. Republish using the stable idempotency key—never generating a new key.
5. Audit the request, attempt, outcome, and responsible operator.

**Never use “purge DLQ” to close unfinished saga compensations.**

## 21. Common anti-patterns and fixes

| Anti-pattern | Why it is dangerous | Alternative |
|---|---|---|
| Wrapping DB update + RabbitMQ publish in `@Transactional` assuming atomicity | Two resources do not share a DB transaction by default | Local transaction + transactional outbox |
| Treating publisher confirm ACK as Payment success | Broker only confirms publish | Wait for `PaymentAuthorized` + provider outcome |
| Consumer ACKing before business commit | Crashes lose redelivery | ACK after commit |
| Using `basicAck(tag,true)` accidentally ACKing batches | Can ACK uncommitted messages | Single ACK `multiple=false` or tight coordinator |
| Changing `commandId` on every retry | Provider/participant treats it as a new operation | Stable command ID / idempotency key |
| Unconditionally running ReleaseInventory on every compensation message | Double-credits stock | Row lock + reservation status guard + inbox |
| Treating Payment timeout as DECLINED | Provider may have authorized | `UNKNOWN` + query/reconciliation |
| Voiding an already captured authorization | May need refund rather than void | State machine aligned with provider contract |
| Sending compensation commands then immediately marking CANCELLED | Commands may sit in queues/DLQs | Wait for committed results or reconcile |
| Ignoring all late successes | Uncompensated side effects can linger | Late-result guard and remediation |
| Relying solely on event timestamps for causal ordering | Clock skew, concurrent publishes | Per-aggregate sequence/version |
| One shared queue for all participants | Competing consumers receive wrong commands | Dedicated queues/bindings |
| Assuming all quorum DLX transfers are at-least-once | Default quorum source behavior is at-most-once | Verify strategy/prerequisites |
| Retrying every error with infinite `requeue=true` | Hot poison loops, consumer starvation | Backoff + cap + DLQ/manual triage |
| Holding saga state in JVM memory | Crashes lose progress | Durable DB state machine |
| Using RabbitMQ DLQ presence to prove compensation ran | DLQ holds transport messages, not business state | Participant business state + audit |
| Two workers claiming one outbox item and overwriting `SENT` | Races/duplicates/lease expiry | Atomic claim + fencing/conditions + idempotent receiver |
| Deleting saga history after compensation | Loses explainability for repairs | Append-only history, proper retention |
| Emitting a compensating event to “undo” a sent email | Emails cannot be unsent | Send correction notification |
| “Retry until success” with no deadline | Cost/API exhaustion, stuck sagas | Retry budget + escalation |

### 21.1. Warning signs of confusing transport with business state

Examine statements like these carefully:

> “All queues are empty, so the order is paid and shipped.”

False, because consumers may have ACKed on error, DLX routed messages to parking, or business operations remain pending.

> “Payment timed out, meaning no charge occurred; send a new authorization.”

False, because the initial request may have reached the provider. Preserve the idempotency key and reconcile.

> “Once `ReleaseInventory` is in RabbitMQ, we can mark the order canceled.”

False, because the command may sit unconsumed, hit a DLQ, or be rejected by the participant. Wait for a verified event/result.

> “Switching to quorum queues eliminates lost data and duplicates across the saga.”

False, because queue durability, confirmed publishes, ACKs, deduplication, and compensation are separate layers; quorum does not create exactly-once business outcomes.

## 22. Scenario lab — saga compensation when Shipping fails

This lab focuses on **observing state transitions and invariants**, without creating real payments or invoices. Environment needed:

- Test RabbitMQ vhost `rabbitmq_lab` with user permissions on the lab exchanges/queues.
- Java 17+, Spring Boot with `spring-boot-starter-amqp`, `spring-boot-starter-jdbc`, and a test PostgreSQL database.
- Inject `RABBITMQ_PASSWORD` and JDBC credentials via env/secrets.
- Each participant uses its own local DB/schema or service-isolated sandbox.
- A **mock/stub** Payment Gateway accepting `idempotency key` with a status lookup endpoint; never call a live gateway.

### 22.1. Initial seed data

```sql
-- Inventory lab DB:
INSERT INTO stock_items(sku, available)
VALUES ('SKU-001', 10);

-- Coordinator lab DB:
INSERT INTO order_sagas(
    saga_id,order_id,state,deadline_at
) VALUES (
    'a393748d-1c72-4ef2-96d3-49af113ac0fe',
    'order-9001',
    'PENDING',
    now() + interval '10 minutes'
);
```

**Use only in an empty test database/vhost.** Leftover rows from prior runs should be isolated using fresh tenant/test IDs rather than running `TRUNCATE` on shared data.

### 22.2. Happy path through Inventory and Payment

1. Coordinator commits `PENDING→WAITING_INVENTORY` and inserts outbox `ReserveInventory`.
2. Relay publishes the command to `saga.inventory.commands`, awaits publisher confirm, and checks mandatory returns.
3. Inventory consumer validates `commandId/sagaId/reservationId`; commits stock available `10→8`, reservation `RESERVED`, and outbox `InventoryReserved` in **one DB transaction**.
4. Inventory consumer ACKs the command after commit.
5. Inventory relay publishes the result; coordinator inbox-dedupes, transitions to `WAITING_PAYMENT`, and inserts outbox `AuthorizePayment`.
6. Payment mock receives authorize with stable provider idempotency key; commits operation `SUCCEEDED` and outbox `PaymentAuthorized`.
7. Coordinator receives result, transitions to `WAITING_SHIPPING`, and inserts outbox `CreateShipment`.

**Checkpoint:** Inventory `available=8`, one reservation row, Payment has one succeeded operation, saga in `WAITING_SHIPPING`. Never use zero queue depth as the sole condition.

### 22.3. Force Shipping to fail deterministically

Configure the Shipping mock to return `ShipmentCreationFailed(reason=UNDELIVERABLE_ADDRESS)` for `order-9001`.

The coordinator must:

1. Persist the result/event in inbox and transition to `CANCELLING`.
2. Choose valid compensation: Payment uncaptured ⇒ `VoidAuthorization`.
3. Upon receiving `PaymentVoided`, insert outbox `ReleaseInventory`.
4. Inventory transitions `RESERVED→RELEASED`, increments `available=8→10` transactionally, and writes outbox `InventoryReleased`.
5. Coordinator transitions to `CANCELLED` only after observing/reconciling all compensation results.

```mermaid
flowchart LR
    F["ShipmentCreationFailed"] --> C["Saga CANCELLING"]
    C --> VP["VoidAuthorization"]
    VP --> V["PaymentVoided"]
    V --> RI["ReleaseInventory"]
    RI --> R["InventoryReleased"]
    R --> FIN["Saga CANCELLED"]
```

**This compensation path reflects the lab's chosen ordering contract**. If Inventory could release in parallel with Payment void, explicitly define when the saga discharges responsibility and how both responses reconcile.

### 22.4. Controlled faults to inject in the lab

| Simulated fault | Expected behavior |
|---|---|
| Outbox relay crashes before publish | Row remains pending; relay recovers and sends later |
| Relay crashes after confirm before marking SENT | Duplicate command; Inventory inbox no-ops |
| Inventory crashes after DB commit before ACK | RabbitMQ redelivers; stock not deducted twice |
| Payment API times out after gateway authorized | Operation UNKNOWN, queries provider then emits result; no fresh key authorize |
| Shipping result arrives twice | Coordinator inbox/state guard avoids issuing double void |
| VoidPayment result delayed | Saga stays COMPENSATING_PAYMENT; never flips to CANCELLED |
| ReleaseInventory command arrives twice | Available returns to 10, never 12 |
| `InventoryReserved` arrives after `CANCELLING` | Coordinator detects late side effect, ensures release/remediation |
| Release command lands in DLQ | Saga BLOCKED/MANUAL_INTERVENTION + alert, stays open |
| Coordinator restarts after outbox commit | Relay resumes sending from DB, no lost commands |

### 22.5. Inspection queries

```sql
-- Coordinator DB:
SELECT saga_id,order_id,state,inventory_state,payment_state,
       shipping_state,version,last_error
FROM order_sagas
WHERE order_id='order-9001';

SELECT message_id,routing_key,state,attempts,confirmed_at
FROM saga_outbox
WHERE saga_id='a393748d-1c72-4ef2-96d3-49af113ac0fe'
ORDER BY created_at;

SELECT step,command_id,event_id,action,from_state,
       to_state,recorded_at
FROM saga_step_history
WHERE saga_id='a393748d-1c72-4ef2-96d3-49af113ac0fe'
ORDER BY history_id;

-- Inventory DB:
SELECT reservation_id,state,sku,qty
FROM stock_reservations
WHERE order_id='order-9001';

SELECT sku,available FROM stock_items WHERE sku='SKU-001';
```

**Never run these queries against a single unified database if production separates services**. The example shows **each owner stores its own data**; cross-service reconciliation uses authorized APIs and observability tooling.

### 22.6. Broker CLI reference in the lab container environment

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

These commands only illustrate checking topology and backlogs; they **do not prove** Payment voided or Inventory released. Inspect business DBs and provider/carrier results.

## 23. Saga consistency test matrix

The cases below specify **verification expectations**, not logs from an actual run. Inject faults only against isolated test brokers, databases, and payment/carrier mocks.

| ID | Scenario | Outcome and invariant to verify |
|---|---|---|
| T1 | New saga created | `PENDING`/`WAITING_INVENTORY` committed with matching outbox row |
| T2 | Outbox insert fails during saga creation | Both business update and outbox roll back; no “waiting” saga missing its command |
| T3 | Relay fails to publish because broker is down | Outbox stays pending/unknown; command not lost |
| T4 | Relay publishes with ACK, crashes before marking SENT | Command can resend with same ID; participant deduplicates |
| T5 | Published to existing exchange with no matching binding | Mandatory return fires; do not mark SENT as routed |
| T6 | Exchange routes to wrong queue missing target participant | Return may not fire; topology contract must be validated |
| T7 | Inventory receives duplicate `ReserveInventory` same commandId | Available deducted once; result resendable from outbox |
| T8 | Inventory receives same commandId with different qty | Contract conflict reported; never processed silently |
| T9 | Two orders concurrently reserve low-stock SKU | Conditional update guarantees non-negative available |
| T10 | Inventory commits locally then loses consumer ACK | Redelivery; inbox prevents second reservation |
| T11 | Inventory commits reservation yet outbox insert fails | Entire transaction rolls back; no effect without event intent |
| T12 | Inventory relay publishes duplicate `InventoryReserved` | Coordinator inbox/state guard prevents issuing authorize twice |
| T13 | Result has mismatched sagaId or commandId | No state transition; quarantined/alerted |
| T14 | Result arrives when saga is in another step | No illegal state-machine transition applied |
| T15 | Payment provider times out after authorizing | Operation UNKNOWN; reconciled with same provider key |
| T16 | Payment request retried with **new idempotency key** | Test catches defect, preventing double authorization |
| T17 | Payment result arrives late after coordinator timeout | Order stays closed to progress; void/reconcile triggered |
| T18 | Void command executes before authorization finishes | Participant retains cancellation intent / reconciles late auth |
| T19 | Payment void succeeds yet result event is lost/slow | Outbox relay/resend or coordinator queries status |
| T20 | Void command sent twice | Provider/Payment operation idempotent, no extra void/refund |
| T21 | Payment already captured yet coordinator still sends void | Participant rejects or routes to refund workflow |
| T22 | Capture settled and refund requires manual steps | Saga stays `MANUAL_INTERVENTION`/`REFUND_PENDING`, not `CANCELLED` |
| T23 | Shipping creation fails permanently | Saga begins compensating instead of stranding Inventory/Payment |
| T24 | Shipping label created yet `CreateShipment` result timed out | Coordinator queries carrier before canceling, avoiding duplicate labels |
| T25 | Carrier blocks canceling already-handed-off shipment | No false rollback claim; return/manual workflow initiated |
| T26 | Coordinator sends `ReleaseInventory` twice | Inventory state guard increments stock once |
| T27 | Two different command IDs release the same reservation | `RESERVED→RELEASED` once, subsequent attempt `ALREADY_RELEASED` |
| T28 | Release targets a `CONSUMED` reservation | Stock not auto-incremented; escalated to domain return |
| T29 | Release targets a missing reservation | Does not report fake success; reconciles late reserve |
| T30 | `InventoryReserved` arrives after saga `CANCELLED` | Opens remediation/compensation rather than preserving bad terminal state |
| T31 | Saga cancellation and `PaymentAuthorized` race | Row lock/version CAS serializes transition, late success compensated |
| T32 | Two coordinator instances consume results concurrently | Unique inbox and row locks prevent double advance |
| T33 | `prefetch=1` across two competing consumers | Concurrency still exists; DB state guards preserve invariants |
| T34 | Consumer ACKs before local commit then crashes | Caught as flawed design; work lost without DLQ |
| T35 | Consumer ACKs after commit yet ACK is lost | Message redelivered; business effect not duplicated |
| T36 | Compensation message routed to DLQ | Saga stays incomplete; alert/owner/approved replay |
| T37 | Quorum source uses default at-most-once DLX | Never assume DLQ guarantees delivery merely from quorum |
| T38 | Quorum source uses at-least-once DLX properly, target down | Source retains pending messages; resource/backpressure alerts |
| T39 | Changing dead-letter strategy while messages pending | Assess risk of dropping outstanding dead letters and seek approval |
| T40 | Unbounded `basicNack(requeue=true)` retry loop | Fails; requires backoff/max attempts/parking |
| T41 | Coordinator restarts in `WAITING_PAYMENT` | Recovers from DB deadlines/outbox; zero state loss |
| T42 | Outbox lease expires while old worker still publishes | Duplicates possible; fencing/receiver idempotency handles |
| T43 | Publisher confirm timeout | Never assume broker missed it; retry stable command ID |
| T44 | Command/result arrives with wrong schemaVersion | Never blindly mutate state; quarantine and log error |
| T45 | Notification sent email prior to saga cancel | Never “undo” email; send correction notice if needed |
| T46 | Command from a different saga shares `orderId` | Validate ownership/generation; avoid wrong compensation |
| T47 | Compensating step succeeded yet audit DB failed to commit | Never ACK/close saga before durable state aligns |
| T48 | Saga deadline expires while participant still processing | Timeout != failure; reconcile/handle late result |
| T49 | Saga stuck compensating past SLO | Alert + `MANUAL_INTERVENTION`, never force `CANCELLED` |
| T50 | Already `COMPLETED` yet stale `ShipmentCreated` arrives | Deduplicate/ignore after checks; emit no new compensation |

### 23.1. Focus tests on **invariants**, not merely status strings

After any testcase involving rejections, retries, or duplicates, assert:

\[
\text{stock.available} \geq 0
\]

and (in the single-reservation lab scope):

\[
\text{stock.available} + \text{qty currently RESERVED} = \text{total stock in lab scope}
\]

If 2 items were reserved from 10 available and released once, available must return to **10, not 12**.

Additionally:

- One `commandId` never produces two business side effects.
- A saga advances only from expected states/versions.
- A `CANCELLED` saga holds no unreconciled authorized payments or active reservations, unless an explicitly approved and represented business exception applies.
- `COMPLETED` matches business state, not merely broker ACKs.

### 23.2. Distinguish “at-least-once message delivery” from “business once”

A test case showing **two deliveries** of `ReserveInventory` yet **one reservation record** is a **pass**, not a RabbitMQ bug. The real target is **idempotent effects** under duplicates, not trying to force the broker never to redeliver.

### 23.3. Recording reproducible test details

Template:

```text
testId
rabbitmqVersion / queueType / confirmMode / DLXPolicy
springAmqpVersion / JavaClientVersion
sagaId / orderId / commandId / eventId
initialSagaState / inventoryState / paymentState
faultInjectedAt = BEFORE_COMMIT | AFTER_COMMIT_BEFORE_ACK | ...
expectedStateTransitions
observedDBRows / outboxRows / queueDepth / DLQ
expectedInvariants
PASS / FAIL / unresolved
```

Never report “50 tests passed” when only a **test plan table** exists. Execute tests and capture evidence in a real test environment during QA/rollout.

## 24. Practice exercises with answers

### Exercise 1 — Can a local rollback compensate Payment?

Order Service uses `@Transactional`. It publishes `AuthorizePayment` and then updates Order status; the update fails and triggers DB rollback.

**Question:** Is it guaranteed Payment did not authorize?

**Answer:** No. RabbitMQ publishing and the Payment API do not automatically participate in Order's DB transaction. Use an outbox and saga state machine; if the side effect occurred, compensate/reconcile.

### Exercise 2 — Reservation released twice

Inventory has available=8 and a reservation of qty=2 in state `RESERVED`. Two `ReleaseInventory` commands arrive due to publisher retries.

**Question:** What is the correct final `available` count?

**Answer:** **10**, not 12. Use row locking, state guard `RESERVED→RELEASED`, and inbox idempotency; the second execution is a no-op/`ALREADY_RELEASED`.

### Exercise 3 — Payment timeout

Coordinator sends authorize and waits 5 seconds without a result, yet the provider received the request.

**Question:** May the service send an authorize command with a new provider key?

**Answer:** No. Mark outcome `UNKNOWN` and query/reconcile with the old key; a timeout does not prove failure.

### Exercise 4 — Choosing void vs. refund

An order is canceled. Payment state is `CAPTURED` and settled.

**Answer:** Do not call void meant for uncaptured authorizations. Run a refund/adjustment per provider and business rules, staying in `REFUND_PENDING` until confirmed.

### Exercise 5 — Shipment already handed to carrier

`CancelShipment` returns “cannot cancel after handoff”.

**Answer:** The saga cannot simply roll back. Switch to a return/recall/compensation workflow and `MANUAL_INTERVENTION` with owner/SLA if required.

### Exercise 6 — Two services need the same event

Inventory and Notification both consume `OrderCreated` from **one queue**.

**Answer:** Invalid topology if both need every event. Use **one dedicated queue per service** bound to the same exchange; competing consumers on a single queue split messages.

### Exercise 7 — Does a publisher confirm equal `PaymentAuthorized`?

Coordinator publishes `AuthorizePayment` and receives confirm ACK.

**Answer:** No. It only indicates the broker handled the publish. Wait for `PaymentAuthorized` matching `sagaId`/`commandId` and verified provider/local outcome.

### Exercise 8 — ACK lost after commit

Inventory commits reservation and outbox event, sends ACK, and drops the connection.

**Answer:** The broker may redeliver; the inbox unique command ID and reservation guard prevent deducting stock twice, while the outbox still guarantees result delivery.

### Exercise 9 — Compensation message in the DLQ

`VoidAuthorization` is rejected for invalid schema and routed to the parking DLQ; Coordinator already dispatched the command.

**Answer:** Do not mark the saga `CANCELLED`. There is no evidence of void; fix the contract, perform an approved replay, and reconcile with the provider.

### Exercise 10 — Stale event arrives after `CANCELLING`

The saga times out Payment and enters compensation. `PaymentAuthorized` arrives late.

**Answer:** Do not reopen the order; confirm whether the authorization exists and enforce idempotent void/refund with the provider, updating saga compensation state.

### Exercise 11 — Money captured and email sent

After Shipping fails, the system wants to undo both the payment capture and the confirmation email.

**Answer:** Payment likely needs a refund/credit note; the email cannot be pulled back from the user's inbox, so send a correction notice. The two compensations have different semantics.

### Exercise 12 — Using delivery tag as a key

A consumer persists `deliveryTag=12` to deduplicate result events.

**Answer:** Wrong. Delivery tags are channel-scoped and can repeat after reconnects. Use `eventId`/`commandId` with DB unique constraints.

### Exercise 13 — Two coordinator instances per saga

Both instances receive `InventoryReserved` concurrently.

**Answer:** Unique transactional inbox and `SELECT ... FOR UPDATE`/CAS version checks prevent double transitions; outbox message IDs stay stable.

### Exercise 14 — When to use choreography?

Three services send independent notifications after `OrderCompleted` with no cross-service compensation.

**Answer:** Choreography/pub-sub fits well: each service uses its own queue and stays idempotent. Meanwhile, core order/payment/inventory consistency may still warrant an orchestrated saga.

### Exercise 15 — Unrecoverable for 24 hours

A Payment operation stays `UNKNOWN` for a day because a provider outage blocks verification.

**Answer:** Do not blindly assume `FAILED`/`CANCELLED`. Set `MANUAL_INTERVENTION`/`PAYMENT_OUTCOME_UNKNOWN` with an owner, deadline, audit trail, and safe reconciliation/compensation procedure.

### Exercise 16 — Do quorum queues guarantee compensation?

The system enables quorum queues for all commands.

**Answer:** No. Quorum supports message storage/availability under quorum rules; business state, compensation correctness, provider idempotency, and DLX transfer strategies must still be engineered explicitly.

### Exercise 17 — Reservation already `CONSUMED`

A `ReleaseInventory` command arrives after the order already shipped out of the warehouse.

**Answer:** Never increment available as if the reservation were still open. Route to a return/stock-adjustment workflow with evidence, potentially requiring manual intervention.

### Exercise 18 — Choosing saga boundaries

A flow requires “never charge when out of stock”. Should `AuthorizePayment` precede `ReserveInventory`?

**Answer:** Valid for some businesses if authorizations void easily and holds are well managed, though tradeoffs require evaluation. To avoid holding customer funds when stock is missing, reserve first and authorize second; enforce ordering explicitly rather than relying on RabbitMQ.

## 25. Quick review questions

**Q1.** Is a saga a single ACID transaction spanning multiple databases?

**A:** No. A saga coordinates **multiple local transactions** and compensating actions to reach eventual business consistency.

**Q2.** Does RabbitMQ automatically roll back Payment when Shipping fails?

**A:** No. It transports commands/events; business services/coordinators must decide the proper void/refund actions.

**Q3.** Is a compensating transaction a `ROLLBACK` of a committed local transaction?

**A:** No. It is a **new business transaction** with its own side effects, failure modes, and idempotency requirements.

**Q4.** Why does a refund differ from a void?

**A:** Void applies to an uncaptured authorization per gateway support; refund reverses captured/settled funds and can incur fees/SLAs.

**Q5.** Can a sent email be “compensated” by deleting a RabbitMQ message?

**A:** No. The email already reached the recipient; send a correction notice if needed and record the history.

**Q6.** What purpose does a pivot step serve?

**A:** It separates the compensatable zone from the post-commitment hard-to-reverse zone, where forward recovery or different compensations apply.

**Q7.** How do choreography and orchestration differ?

**A:** Choreography lets services react to events; orchestration uses a coordinator emitting commands and maintaining the saga state machine.

**Q8.** Can choreography omit storing state completely?

**A:** Not by default. Services must still persist local processing/idempotency, and the system needs a way to observe end-to-end outcomes.

**Q9.** Does one shared queue deliver `OrderCreated` to three services?

**A:** No. Consumers on the same queue compete; each subscriber needs its own queue/binding if all need every event.

**Q10.** What does a publisher confirm ACK on `AuthorizePayment` prove?

**A:** That the broker handled publishing per its semantics—not that the provider authorized payment.

**Q11.** When should a manual consumer `basicAck` occur?

**A:** After local DB transaction commit or durable handoff into an equivalent workflow; never immediately upon receipt or queueing in RAM.

**Q12.** What can happen if an ACK is lost after DB commit?

**A:** Redelivery. Inbox unique keys and state guards prevent duplicating side effects.

**Q13.** Why avoid using delivery tags as idempotency keys?

**A:** Tags are channel-scoped and can reset or collide across channels.

**Q14.** When an outbox relay times out, may it generate a fresh `commandId`?

**A:** Not for the same logical operation. Keep `commandId`, retry with backoff and an idempotent receiver, or reconcile if the effect cannot safely repeat.

**Q15.** If two duplicate `ReleaseInventory` commands arrive, can stock be added twice?

**A:** It must not happen. Unique inbox keys and `RESERVED→RELEASED` guards inside a DB transaction/lock preserve the invariant.

**Q16.** If `ReleaseInventory` arrives before `ReserveInventory`, may it report compensation succeeded?

**A:** Not while the effect is ambiguous. Use cancellation intents/tombstones and reconciliation so late reserves cannot lock stock on canceled orders.

**Q17.** Does a Payment HTTP timeout definitely mean declined?

**A:** No. Outcome is `UNKNOWN`; use stable provider keys and query/reconcile.

**Q18.** Is a saga in `CANCELLING` equivalent to `CANCELLED`?

**A:** No. Voids, refunds, stock releases, or returns may still be unfinished.

**Q19.** Does a compensation message sitting in a DLQ mean compensation finished?

**A:** No. It is quarantined awaiting investigation/retry, so the saga needs an owner and a blocked state.

**Q20.** Do quorum queues make a saga exactly once?

**A:** No. Quorum provides replicated storage/availability under quorum conditions, not business-effect deduplication or distributed ACID transactions.

**Q21.** Why must late `PaymentAuthorized` events arriving after timeout still be handled?

**A:** An authorization may exist and require void/refund/reconciliation; ignoring it can leave funds held indefinitely.

**Q22.** What if a saga is already `CANCELLED` when Inventory late-reports `Reserved`?

**A:** Open remediation/compensation state and release the reservation under business guards; never keep a false clean terminal state.

**Q23.** Must an outbox row share a transaction with the business state update?

**A:** Yes in transactional outbox: atomic local DB commit guarantees the effect and publish intent exist together.

**Q24.** Do outbox + inbox guarantee zero duplicate messages?

**A:** No. They ensure **idempotent business effects** and crash recovery even when messages are resent or redelivered.

**Q25.** What protects transitions when multiple concurrent events hit one saga?

**A:** Row-level locks or optimistic version/CAS checks in the coordinator DB, paired with schema/command validation and unique inboxes.

**Q26.** Per-order sequence or timestamps to prevent out-of-order processing?

**A:** Authoritative sequence/version numbers fit causal ordering; client timestamps suffer from clock skew.

**Q27.** Does setting `prefetch=1` on two consumers make all DB commits FIFO?

**A:** No. Two consumers still execute concurrently; per-key ordering/state guards in the application remain necessary.

**Q28.** Why avoid calling a Payment provider inside a long DB transaction?

**A:** It holds locks causing contention without achieving ACID with the HTTP provider. Persist intent, call the provider with an idempotency key, then persist outcome.

**Q29.** Can a system close sagas just because all RabbitMQ queues are empty?

**A:** No. Reconcile business DBs, provider/carrier outcomes, compensation results, and pending outbox/DLQ entries.

**Q30.** Must a saga failing after its pivot always run reverse compensation for all prior steps?

**A:** No. Some effects are irreversible or require regulatory adjustments; design forward recovery / manual intervention per domain contract.

## 26. References

Saga material covers **application architecture patterns**, while RabbitMQ docs cover broker transport and guarantees. Always verify against your exact **RabbitMQ version, queue type, Java Client/Spring AMQP version, and payment/shipping provider API contracts**.

- [Microsoft Learn — Saga distributed transactions pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga): orchestration, choreography, compensations, and non-compensatable steps.
- [Microservices.io — Saga pattern](https://microservices.io/patterns/data/saga.html): local transactions, choreography/orchestration, semantic locks, and isolation issues.
- [Microservices.io — Transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html): solving dual-write between business DBs and brokers.
- [Microservices.io — Idempotent consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html): duplicate handling and processed message IDs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer/publisher confirms, manual ACKs, delivery tags, and NACKs.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`/`basic.return`, unroutable publishes, and producer reliability.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, FIFO enqueueing, multiple consumers, and ordering caveats.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting outstanding deliveries.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, routing/policies, and transfer limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, and prerequisites for at-least-once dead-lettering.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failures, redeliveries, duplicates, and restarts/recovery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, consumer callbacks, confirms, returns, and recovery.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): MANUAL/AUTO ACK, concurrency, and prefetch.
- [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handling and retry/reject semantics.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlation data and publisher confirms/returns.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): local transaction boundaries and `@Transactional`.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks and `SELECT ... FOR UPDATE`.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): concurrency/consistency in local databases.

### 26.1. Questions to prove in a real project

| Question | Where to verify? |
|---|---|
| Did Payment actually authorize/void/capture/refund? | Payment DB + provider status/idempotency API |
| Did Inventory release the exact quantity without duplication? | Reservation DB, transaction/unique keys |
| Did Coordinator dispatch commands only after DB commit? | Saga DB + outbox, relay confirmations |
| Were result events applied once in terms of effect? | Inbox + saga version history |
| Which messages are unrouted or sitting in DLQs? | Exchange bindings, returns, source/DLQ metrics |
| Did consumers ACK after commit rather than before? | Code paths, transactional integration tests |
| Was a timeout network-related or a business failure? | Participant/provider tracing and reconciliation |
| Does post-pivot failure require forward recovery? | Domain policies, carrier/provider legal obligations |
| Can a compensation command be safely replayed? | Operation state, idempotency key, approval, and audit |
| Which sagas are stuck past SLO? | Durable saga state, deadline monitors, manual queues |

## 27. Summary

**A saga achieves business consistency across multiple local transactions; RabbitMQ transports commands and events rather than acting as a distributed transaction coordinator.** When Inventory has reserved stock, Payment has authorized funds, and Shipping fails, the system must execute **valid compensating business transactions** such as voiding authorizations and releasing reservations, while handling non-immediately-reversible steps (refunds, return shipments, credit notes, correction emails).

Reliable saga design requires a **durable state machine, command/result contracts with stable identities, transactional outbox + idempotent inbox, manual ACKs after local commits, publisher confirms/returns, backoff retries, timeout reconciliation, late-success handling, and domain-state-guarded compensation**. Coordinators must never mark a saga `CANCELLED` just because compensation commands were published; verified results or reconciliations must prove all side effects were resolved.

Quorum queues, DLX/DLQs, prefetch, routing, and confirms build a more dependable pipeline, yet **they do not magically turn at-least-once messaging into exactly-once business effects**. A saga is truly safe only when it simultaneously protects **database invariants, provider idempotency, compensation correctness, observability, and operational permissions**. What matters in the end is not “all queues are empty”, but that **Order, Inventory, Payment, Shipping, and outstanding compensation obligations reach a consistent, verifiable, and recoverable business state**.
