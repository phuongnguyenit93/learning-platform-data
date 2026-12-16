# Verifying Sagas and Compensation Steps When a Component Fails

## 1. Why Can a Distributed Workflow Not Simply Roll Back One Transaction?

An order placement flow typically spans multiple independent components:

1. Order API creates the order in PostgreSQL.
2. Inventory service reserves stock quantity.
3. Payment service authorizes payment.
4. Shipping service creates a shipment.
5. Notification service notifies the customer.

Each service has its own database, transaction, and processing timeline. There is no single PostgreSQL transaction covering all systems. When the Shipping service fails after stock was reserved and payment was authorized, rolling back the `orders` row in Order service's database **does not automatically release stock**, void the authorization at the Payment provider, or delete the shipment already created at the Shipping provider.

This is a **distributed consistency** problem. A common solution is a Saga: breaking the workflow into **local transactions** that commit independently, persisting progress, and executing **compensating actions** to restore an acceptable business state if a later step fails.

In the **Distributed Consistency** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, we learn integration testing of real interactions across **APIs, services, databases, messaging, and external dependencies** using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation. This lesson focuses on gathering evidence that:

- Each Saga step has durable state and can resume after a restart.
- Failures are classified accurately: retry, branch transition, start compensation, or require manual intervention.
- Compensation steps genuinely invoke required dependencies and return the system to a valid business state.
- Duplicate events, timeouts, process crashes, reordering, and rebalancing neither create duplicate side effects nor lose progress.
- Tests observe the database, broker, and provider stubs rather than merely checking a method return value.

**Key takeaway:** A Saga does not turn multiple databases into one global ACID transaction. It coordinates multiple local transactions and business-meaningful compensating actions.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish Sagas from distributed transactions / 2-phase commit and single-database rollbacks.
2. Model workflows using orchestration or choreography.
3. Identify local transactions, events/commands, Saga states, and completion boundaries.
4. Design compensating actions with real business semantics, including irreversibility.
5. Protect each step with idempotency keys, inbox/deduplication, outbox, and optimistic locking.
6. Distinguish transient errors, permanent errors, unknown-outcome timeouts, and compensation failures.
7. Test retries, reverse-order compensation, duplicate/out-of-order events, crashes, and manual intervention.
8. Use JUnit, Spring Boot, PostgreSQL/Kafka Testcontainers, and HTTP fake servers to verify real workflows.
9. Collect evidence across Saga state, DB rows, outbox, broker, and provider request journals in CI.

## 2. A Saga Is a Sequence of Local Transactions and Compensations

Suppose an order flow has three forward steps:

| Order | Forward action | Success outcome |
| --- | --- | --- |
| 1 | ReserveInventory | Stock is reserved |
| 2 | AuthorizePayment | Payment is authorized |
| 3 | CreateShipment | Shipment is created |

If step 3 fails permanently, the Saga can compensate in reverse order:

| Compensation order | Compensating action | Goal |
| --- | --- | --- |
| 1 | VoidPaymentAuthorization | Void the payment authorization |
| 2 | ReleaseInventory | Release reserved stock quantity |

Once compensation completes, the order can transition to CANCELLED or FAILED_COMPENSATED depending on the domain model.

```mermaid
sequenceDiagram
    participant O as Order/Saga Orchestrator
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>I: ReserveInventory(sagaId)
    I-->>O: InventoryReserved
    O->>P: AuthorizePayment(sagaId)
    P-->>O: PaymentAuthorized
    O->>S: CreateShipment(sagaId)
    S-->>O: ShipmentFailed (permanent)
    O->>P: VoidPaymentAuthorization(sagaId)
    P-->>O: PaymentVoided
    O->>I: ReleaseInventory(sagaId)
    I-->>O: InventoryReleased
    O->>O: Mark saga compensated
```

Each service owns its own transaction. The Saga coordinator only knows **confirmed progress** via responses/events and dispatches the next command.

### 2.1. Forward Actions Are Not Erased from History

When `ReserveInventory` succeeds and is later compensated, the `InventoryReserved` event still happened. `ReleaseInventory` is a new action with its own audit record and timestamp. Never delete traces of the earlier step to pretend it never occurred.

### 2.2. Compensation Is Not a Perfect Mathematical Inverse

- Voiding an authorization differs from refunding a captured charge.
- Canceling a shipment may incur a cancellation fee.
- A sent email cannot be recalled from a recipient's inbox.
- An expired booking may no longer have availability to rebook.
- Released inventory may already be purchased by another customer before the Saga retries reserving.

A compensating action is **business remediation**, not bit-for-bit restoration of prior state. The design must specify acceptable final states, incurred fees, customer notifications, and manual review paths.

## 3. How Does a Saga Differ from Rollback and 2-Phase Commit?

| Mechanism | Coordination model | Failure behavior | Cost/limitations |
| --- | --- | --- | --- |
| Local DB transaction | Single transaction manager over one resource | Atomic commit or rollback within that resource | Does not span other services |
| Saga | Multiple local transactions + compensations | May commit partially; runs retries/compensation to converge | Eventual consistency; needs idempotency and state machine |
| 2-phase commit (2PC) | Coordinator prepares then commits/rolls back participating resources | Resources may hold locks while awaiting decision | Requires resource/driver support; coupling and availability tradeoffs |
| Best-effort rollback by deleting rows | Deleting data in one place directly | External side effects remain | Prone to inconsistent state and lost audit trail |

Sagas fit when services own separate data and avoid holding long distributed transactions. 2PC can fit certain systems with supporting transaction managers/resources; do not claim 2PC is always unusable or Sagas are always superior. Choose based on latency, consistency, lock duration, supportability, and operations.

### Eventual Consistency Must Be Explicit

While a Saga is compensating, states may look like:

- Order created but PENDING.
- Inventory reserved.
- Payment authorized.
- Shipment not yet created.
- Compensation in progress.

Read models may temporarily observe these intermediate states. UIs/APIs must distinguish PENDING, COMPENSATING, CANCELLED, and MANUAL_REVIEW; never display “completed” before the agreed completion boundary.

## 4. Orchestration and Choreography

### 4.1. Orchestration: One Coordinator Drives Progress

An orchestrator persists Saga state and dispatches commands to each service. Upon receiving result events, it decides the next forward or compensating step.

```mermaid
flowchart TD
    A["Start order Saga"] --> B["Reserve inventory"]
    B --> C{"Reserved?"}
    C -->|"No"| X["Fail order"]
    C -->|"Yes"| D["Authorize payment"]
    D --> E{"Authorized?"}
    E -->|"No"| R["Release inventory"]
    E -->|"Yes"| F["Create shipment"]
    F --> G{"Created?"}
    G -->|"Yes"| H["Confirm order"]
    G -->|"No"| I["Void payment authorization"]
    I --> J["Release inventory"]
    J --> K["Mark compensated"]
```

Strengths:

- Overall flow and status are easy to inspect in one place.
- Compensation ordering rules can be expressed explicitly.
- Easy to identify which step is pending, retrying, or in manual review.

Tradeoffs:

- The orchestrator is a critical component needing HA, persistence, and versioning.
- Centralizing too much domain logic increases coupling.
- The coordinator must never hold a DB transaction open during slow HTTP/Kafka calls.

### 4.2. Choreography: Services React to Events

Each service emits an event after its local transaction; downstream services subscribe and act on events.

```mermaid
flowchart LR
    O["OrderCreated"] --> I["Inventory Service"]
    I -->|"InventoryReserved"| P["Payment Service"]
    I -->|"InventoryRejected"| C["Order cancellation handler"]
    P -->|"PaymentAuthorized"| S["Shipping Service"]
    P -->|"PaymentRejected"| R["Release inventory"]
    S -->|"ShipmentCreated"| F["Order completed"]
    S -->|"ShipmentFailed"| V["Void payment"]
    V -->|"PaymentVoided"| R
    R -->|"InventoryReleased"| X["Order compensated"]
```

Strengths: each service owns its own logic without a central coordinator calling every step. Tradeoffs: end-to-end workflow is harder to trace, event dependencies can form loops, and compensation ordering / completion definitions must be designed explicitly.

### 4.3. When to Choose Which?

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Multi-branch workflows with multiple compensations | Usually easier to read | Can scatter across many handlers |
| Logic ownership | Coordinator understands the workflow | Each service understands its own reactions |
| Progress visibility | Centralized Saga state | Requires correlation/tracing across events |
| Process changes | Update coordinator and contracts | Coordinate event contracts across participants |
| Failure/replay | Coordinator manages transitions | Every participant must handle duplicates/loops |
| End-to-end testing | Can assert the state machine directly | Must observe multiple event handlers |

There is no default choice for all systems. Either way, local transactions, durable event publishing, idempotency, and compensating actions are still required.

## 5. Define the State Machine Before Writing Code

Do not represent an entire Saga with a single boolean `success`. A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> RESERVING_INVENTORY
    RESERVING_INVENTORY --> AUTHORIZING_PAYMENT: InventoryReserved
    RESERVING_INVENTORY --> FAILED: InventoryRejected
    AUTHORIZING_PAYMENT --> CREATING_SHIPMENT: PaymentAuthorized
    AUTHORIZING_PAYMENT --> COMPENSATING_INVENTORY: PaymentRejected
    CREATING_SHIPMENT --> COMPLETED: ShipmentCreated
    CREATING_SHIPMENT --> COMPENSATING_PAYMENT: ShipmentFailed
    COMPENSATING_PAYMENT --> COMPENSATING_INVENTORY: PaymentVoided
    COMPENSATING_INVENTORY --> COMPENSATED: InventoryReleased
    COMPENSATING_PAYMENT --> MANUAL_REVIEW: VoidFailed permanently
    COMPENSATING_INVENTORY --> MANUAL_REVIEW: ReleaseFailed permanently
```

State names may vary, yet you must distinguish at least:

| State | Meaning |
| --- | --- |
| STARTED | Saga durably created |
| RESERVING_INVENTORY | Waiting for inventory reservation result |
| AUTHORIZING_PAYMENT | Waiting for authorization |
| CREATING_SHIPMENT | Waiting for shipment |
| COMPLETED | All success criteria confirmed |
| COMPENSATING_* | One or more compensating actions in flight |
| COMPENSATED | All mandatory compensations confirmed complete |
| FAILED | Failed before side effects requiring compensation, or terminal per policy |
| MANUAL_REVIEW | Cannot converge safely automatically; human intervention needed |
| CANCELLED | Business cancellation as defined by the domain |

**Do not equate FAILED with COMPENSATED.** A Saga can have failed without finishing compensation; that state still needs retries or intervention.

### 5.1. Step Status Must Also Be Persisted

A step table or state payload can record:

- `step_name`
- `status`: PENDING, IN_PROGRESS, SUCCEEDED, RETRY_WAIT, COMPENSATING, COMPENSATED, FAILED
- `attempt`
- `command_id`
- `idempotency_key`
- `started_at`, `completed_at`
- `last_error_code`
- `next_retry_at`

Do not persist only `current_step` if the workflow needs auditing, replays, per-step retries, and history investigation.

### 5.2. Transitions Must Be Guarded

A late event must never revert a Saga from `COMPENSATING_INVENTORY` back to `COMPLETED`. Every transition should verify:

- `sagaId` matches.
- `eventId` has not already been processed.
- Step and `correlationId` match.
- Current state permits the event.
- Version/sequence is not older than already-applied state.
- Result belongs to the expected attempt or idempotency key.

## 6. Compensating Actions: Design Each as a First-Class Use Case

Compensation needs an explicit contract, not just an `undo` method.

| Forward step | Compensation | Conditions and limits |
| --- | --- | --- |
| Reserve inventory | Release reservation | Release only the reservation owned by this Saga |
| Authorize payment | Void authorization | Only while authorization is uncaptured/unsettled |
| Capture payment | Refund payment | May be slow, incur fees, and run asynchronously |
| Create shipment | Cancel shipment | May be rejected once dispatched |
| Create booking | Cancel booking | May incur a cancellation fee |
| Send email | Cannot recall | Can send a follow-up correction/notice email |
| Grant access | Revoke access | Must verify access was not transferred or policy-changed |

### 6.1. Compensation Must Be Idempotent

If `ReleaseInventory` times out, the Saga does not know whether the service already released stock. On retry, the compensation command must re-run safely:

`idempotencyKey = sagaId + ":" + stepName + ":compensate"`

A service receiving the same key must return the recorded result or verify current state; it must never release twice and double available inventory.

### 6.2. Compensate in Reverse Order When Dependencies Require It

If `CreateShipment` fails, there is no shipment to cancel. Yet a payment authorization and inventory reservation already exist. Voiding payment authorization first and then releasing inventory is sensible when required by the domain.

Order is not always a simple reversed list. Independent steps can run in parallel, and compensations can have their own dependencies. Model a **compensation dependency graph** rather than blindly looping backward.

### 6.3. Compensation Must Never Pretend to Succeed

If a provider returns 503 or times out, the state should be `COMPENSATION_RETRY_PENDING`, not `COMPENSATED`. If the provider leaves the outcome unknown, reconcile/query status before issuing repeated side-effecting compensation commands.

## 7. Retry, Compensate, or Manual Review: Error Classification

| Error | Example | Typical appropriate action |
| --- | --- | --- |
| Transient technical | Connection timeout, HTTP 503, broker briefly unavailable | Bounded retry with backoff/jitter |
| Business rejection | Insufficient stock, payment declined | Branch per business rules or compensate prior successful steps |
| Permanent validation | Invalid SKU, unsupported event schema | Stop forward flow, do not retry forever; compensate if prior side effects exist |
| Unknown outcome | HTTP timeout when provider may have created shipment | Query/reconcile by idempotency key before retrying/compensating |
| Compensation transient failure | Release inventory briefly unavailable | Retry compensation; Saga remains COMPENSATING |
| Compensation permanent/ambiguous | Unable to void payment or cancel shipment | MANUAL_REVIEW, alert, and store evidence |

### 7.1. Forward Retries Differ from Compensation Retries

Forward retries attempt to finish the workflow. Compensation retries attempt to return the system to a safe state. The two may differ in:

- Backoff schedules and attempt limits.
- Deadlines/SLOs.
- Alerting and ownership.
- Separate idempotency keys per action.
- Separate manual escalation policies.

Do not share one blind retry interceptor without distinguishing command types. Unbounded retries can accumulate costs or hold reservations too long.

### 7.2. Timeouts Do Not Mean the Provider Did Nothing

For example, `CreateShipment` sends a POST, the provider creates the shipment, and the response is lost. The client times out. If the Saga immediately sends another POST with a fresh key, two shipments can be created.

Safer approach:

1. Send an idempotency key deterministic from `sagaId + step`.
2. On timeout, record `OUTCOME_UNKNOWN`.
3. Query the provider by key/reference if supported by the API.
4. If created, record success; if confirmed absent, retry with the same key.
5. If unverifiable, hold in a pending/reconciliation state rather than compensating blindly.

### 7.3. Deadlines and Reservation Expiry

A Saga might hold stock for 15 minutes. Retrying payment beyond the hold duration causes the reservation to expire. Coordinate step timeouts, lease expiry, renewal, and compensation; use injected clocks or short test profiles to verify expiry without sleeping for minutes.

## 8. Every Local Transaction Must Persist State and Intent Durably

Never perform external HTTP/Kafka calls while holding a long DB transaction open. Instead, within one local transaction:

1. Update Saga state.
2. Insert the command/event into the outbox.
3. Commit DB.
4. Relay publishes outbox rows to the broker.
5. Participant executes its local transaction and emits its result event via its own outbox.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant D as Orchestrator DB
    participant R as Outbox Relay
    participant K as Kafka
    participant I as Inventory Service
    O->>D: BEGIN
    O->>D: Update saga state
    O->>D: Insert ReserveInventory command to outbox
    O->>D: COMMIT
    R->>D: Read unpublished outbox
    R->>K: Publish command
    K-->>R: Broker ACK
    I->>K: Consume command
    I->>D: Local transaction: reserve + inbox + result outbox
    I->>D: COMMIT
    R->>K: Publish InventoryReserved
```

### 8.1. Why Is an Outbox Essential?

If code commits DB and then calls Kafka directly:

- DB commits, publish fails → Saga state advanced yet the command never reaches the participant.
- Publish succeeds, DB rolls back/fails → participant runs a command lacking corresponding Saga state.

Transactional outbox persists **business state and publish intent** in the same database transaction. Relays can publish duplicates; consumer inbox/idempotency handles duplicates. Outbox does not make publishing exactly-once by itself; it eliminates the dual-write gap between DB state and durable publish intent.

### 8.2. Participants Also Need an Inbox

A consumer handles commands/events using the pattern:

```text
BEGIN local DB transaction
  INSERT inbox(event_id) ON CONFLICT DO NOTHING
  IF duplicate:
      return prior result / do not repeat effect
  APPLY participant business mutation
  INSERT result event into outbox
COMMIT
ACK/commit broker offset after DB transaction succeeds
```

Inbox marker, mutation, and result outbox should share **the same local transaction**. If the marker commits before the mutation and the mutation fails, replays get skipped erroneously. If the broker offset commits before the transaction, a crash loses the effect.

## 9. Observable and Recoverable Saga Data Model

Illustrative schema:

```sql
CREATE TABLE saga_instance (
    saga_id UUID PRIMARY KEY,
    business_id UUID NOT NULL,
    saga_type VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    current_step VARCHAR(100),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deadline_at TIMESTAMPTZ,
    last_error_code VARCHAR(100)
);

CREATE TABLE saga_step (
    saga_id UUID NOT NULL REFERENCES saga_instance(saga_id),
    step_name VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    idempotency_key VARCHAR(200) NOT NULL,
    external_reference VARCHAR(200),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    last_error_code VARCHAR(100),
    PRIMARY KEY (saga_id, step_name)
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE TABLE inbox_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

This schema is a **learning sample**, not an existing migration in a repository. Add foreign keys/indexes, retention, encryption policies, and partitioning per real workload.

### 9.1. Versions and Optimistic Locking

Multiple events can arrive concurrently: `ShipmentFailed` alongside a late `ShipmentCreated` callback. Use optimistic versioning or compare-and-set so two handlers cannot both transition the Saga from the same stale state.

With JPA:

```java
@Entity
class SagaInstance {
    @Id
    private UUID sagaId;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private SagaState state;

    // State transition methods.
}
```

On an optimistic lock conflict, the transaction must reload and re-evaluate the event against the new state rather than blindly retrying the handler forever. Concurrency tests must verify only one transition wins and no two conflicting commands are emitted.

## 10. Orchestrator Example: Coordinating Forward Flow and Compensation

The code below illustrates **state transition logic**, not a complete Saga framework. `SagaRepository`, `OutboxRepository`, and command records are assumed to be Spring beans/records in the application.

### 10.1. When Inventory Reservation Succeeds

```java
@Service
public class OrderSagaCoordinator {

    private final SagaRepository sagas;
    private final OutboxRepository outbox;

    public OrderSagaCoordinator(
            SagaRepository sagas,
            OutboxRepository outbox) {
        this.sagas = sagas;
        this.outbox = outbox;
    }

    @Transactional
    public void onInventoryReserved(InventoryReserved event) {
        SagaInstance saga = sagas.findByIdForUpdate(event.sagaId())
            .orElseThrow();

        if (saga.isDuplicateOrStale(event.eventId(), event.step())) {
            return;
        }

        saga.markStepSucceeded("reserve-inventory", event.eventId());
        saga.transitionTo(SagaState.AUTHORIZING_PAYMENT);

        outbox.save(OutboxEvent.of(
            UUID.randomUUID(),
            saga.getSagaId(),
            "AuthorizePayment",
            new AuthorizePayment(
                saga.getSagaId(),
                saga.getBusinessId(),
                saga.idempotencyKey("authorize-payment")
            )
        ));
    }
}
```

Transitioning state and writing the command to the outbox in one transaction prevents entering `AUTHORIZING_PAYMENT` without a durable command intent. The relay publishes after commit.

### 10.2. When Creating Shipment Fails Permanently

```java
@Transactional
public void onShipmentFailed(ShipmentFailed event) {
    SagaInstance saga = sagas.findByIdForUpdate(event.sagaId())
        .orElseThrow();

    if (saga.isDuplicateOrStale(event.eventId(), event.step())) {
        return;
    }

    if (saga.getState() != SagaState.CREATING_SHIPMENT) {
        saga.recordIgnoredLateEvent(event.eventId());
        return;
    }

    saga.markStepFailed("create-shipment", event.errorCode());
    saga.transitionTo(SagaState.COMPENSATING_PAYMENT);

    outbox.save(OutboxEvent.of(
        UUID.randomUUID(),
        saga.getSagaId(),
        "VoidPaymentAuthorization",
        new VoidPaymentAuthorization(
            saga.getSagaId(),
            saga.idempotencyKey("void-payment")
        )
    ));
}
```

Upon receiving `PaymentVoided`, the coordinator can enqueue `ReleaseInventory`; only after `InventoryReleased` does it transition to `COMPENSATED`. If voiding fails, retry or move to `MANUAL_REVIEW` per failure classification.

**Note:** never send a request to the Payment provider directly inside the method holding the DB transaction. The method only updates state and outbox; a separate participant/adapter worker executes the network call.

### 10.3. Reaching the Final Compensated State

```java
@Transactional
public void onInventoryReleased(InventoryReleased event) {
    SagaInstance saga = sagas.findByIdForUpdate(event.sagaId())
        .orElseThrow();

    if (saga.isDuplicateOrStale(event.eventId(), event.step())) {
        return;
    }

    saga.markStepCompensated("reserve-inventory", event.eventId());
    saga.transitionTo(SagaState.COMPENSATED);

    outbox.save(OutboxEvent.of(
        UUID.randomUUID(),
        saga.getSagaId(),
        "OrderCompensated",
        new OrderCompensated(
            saga.getSagaId(), saga.getBusinessId()
        )
    ));
}
```

`COMPENSATED` is written only once **every mandatory compensation** has been confirmed. If Payment void finished while Inventory release is still retrying, the Saga stays in `COMPENSATING_INVENTORY`.

## 11. Designing Idempotency for Forward and Compensation Steps

A Saga can resend the same command due to outbox relay retries or consumer restarts. The idempotency key must distinguish **each individual action**, not share one key for the entire Saga.

Example:

```text
sagaId = 9e...

forward:
  reserve-inventory:  sagaId:reserve-inventory
  authorize-payment:  sagaId:authorize-payment
  create-shipment:    sagaId:create-shipment

compensation:
  void-payment:       sagaId:void-payment:compensate
  release-inventory:  sagaId:release-inventory:compensate
```

### Rules for Handling Repeated Commands

- Same key, same payload: return the recorded outcome or in-progress status.
- Same key, different payload: reject as an idempotency conflict.
- New key for an intentional business retry: create only when the contract permits a new action.
- Compensation arriving when the forward action never succeeded: return a no-op/known outcome without increasing stock or issuing an invalid refund.
- Duplicate compensation after already compensating: return the prior outcome without compensating twice.

### Why `sagaId` Alone Is Insufficient

A Saga has multiple forward and compensation steps. If the Inventory service uses `sagaId` alone as the unique key across all actions, `ReserveInventory` could cause `ReleaseInventory` to be treated as a duplicate and skipped. Keys must include **step/action identity** or an equivalent idempotency scope.

## 12. Out-of-Order and Late Events: Preventing State Regression

A provider callback can arrive late:

1. Shipping request times out.
2. Orchestrator starts compensation.
3. Payment authorization is voided.
4. Shipping provider delivers `ShipmentCreated` because the initial request actually succeeded.

You cannot simply discard the late event without checking business risk: a real shipment may exist. The system needs a reconciliation step `CancelShipment` if the provider confirms a shipment was created, or escalation to manual review if it cannot resolve automatically.

### Protecting Transitions

- Every command carries `sagaId`, `step`, `attempt`, `correlationId`, and `idempotencyKey`.
- Every result event carries `eventId`, `causationId`/command ID, step result, and provider reference.
- State transitions check expected state/version.
- Stale events are recorded as ignored/stale without reverting state.
- Late successes can trigger **an additional compensation** rather than being blindly ignored.
- If ordered per business aggregate, include sequence/version; keying Kafka by `sagaId` preserves order within a partition, yet does not eliminate late external callbacks or duplicate events.

### An Invalid State Transition

```text
Current state: COMPENSATING_PAYMENT
Incoming event: ShipmentCreated (causation = old create-shipment command)

Unsafe:
  set state = COMPLETED

Safer:
  record late success
  reconcile provider shipment reference
  enqueue CancelShipment if required
  continue compensation / MANUAL_REVIEW
```

## 13. Failure Windows to Actively Test

| Failure window | Possible state | Safe outcome to verify |
| --- | --- | --- |
| DB state committed, outbox relay has not published | Saga has state/command intent, broker lacks command | Relay restart republishes |
| Broker publish succeeded, relay crashes before marking published | Command may be published twice | Consumer inbox/idempotency blocks duplicate effect |
| Participant external action succeeded, response lost | Outcome unknown | Query/retry with same idempotency key; no second side effect |
| Participant DB committed, result event unpublished | Local effect durable, coordinator unaware | Result outbox relay republishes |
| Coordinator receives result, crashes before state update | Event is redelivered | Inbox/transition idempotency |
| Compensation succeeded, response event lost | Provider compensated, Saga still pending | Retry with same compensation key; provider returns known result |
| Compensation fails permanently | Saga fails to converge | MANUAL_REVIEW, alerts, and reconciliation |
| Old event arrives after terminal state | State already completed/compensated | Ignore/reconcile per version; never reopen Saga arbitrarily |
| Consumer rebalance mid-processing | Duplicate event delivered to another consumer | DB idempotency + offset semantics |
| DB transaction rolls back | State/marker/outbox must roll back together | No command emitted without durable intent |

Tests do not need to kill processes randomly. You can place deterministic test seams/hooks at critical boundaries: after commit before ACK, after provider success before persisting result, or after outbox publish before marking published. Use latches/barriers and deliberate container/context restarts. Avoid `Thread.sleep` hoping a crash happens at the right instant.

## 14. Compensation Failure and Manual Intervention Process

A Saga must never get stuck in `COMPENSATING` forever. Define:

- Max attempts/backoff for compensation.
- Deadlines or reservation leases.
- Error categories eligible for automatic retry.
- Conditions triggering `MANUAL_REVIEW`.
- Responsible team/owner.
- Commands/operator actions permitted to re-run.
- Audit trail and stable idempotency keys preserved across manual retries.
- Customer handling/refunds/remediation when original state cannot be restored.

### Compensation-Failure State Machine

```mermaid
stateDiagram-v2
    [*] --> COMPENSATING
    COMPENSATING --> COMPENSATED: all required actions confirmed
    COMPENSATING --> COMPENSATION_RETRY_PENDING: transient error
    COMPENSATION_RETRY_PENDING --> COMPENSATING: retry due
    COMPENSATING --> MANUAL_REVIEW: attempts/deadline exceeded
    MANUAL_REVIEW --> COMPENSATING: operator approved retry
    MANUAL_REVIEW --> MANUALLY_RESOLVED: operator records resolution
    COMPENSATED --> [*]
    MANUALLY_RESOLVED --> [*]
```

### Never Use COMPENSATED to Mean “Compensation Command Sent”

Distinguish at least three states:

- `COMPENSATION_REQUESTED`: command durably persisted.
- `COMPENSATION_IN_PROGRESS`: participant executing.
- `COMPENSATED`: provider/participant confirmed compensation completed per contract.

Having only an outbox row `ReleaseInventory` without `InventoryReleased` does not establish that inventory has been released.

## 15. Test Each Compensation Type Independently Before Full Saga Tests

Each compensating action is itself a use case needing dedicated tests.

### 15.1. Inventory Release

- Reservation exists and belongs to `sagaId` → releases once.
- Reservation already released → returns same outcome without incrementing stock twice.
- Reservation missing → no-op or domain error per contract.
- Reservation belongs to a different Saga → must not be released.
- Inventory provider temporarily unavailable → retryable failure, stays uncompensated.
- Release expired or already consumed → reconciliation/manual path.

### 15.2. Payment Void / Refund

- Authorization uncaptured → void.
- Authorization already captured → void is invalid; refund if permitted by business rules.
- Payment already voided → duplicate request returns known result.
- Provider times out after receiving void → query by authorization/idempotency reference.
- Refund pending → Saga must not record `COMPENSATED` if refund is mandatory compensation.
- Refund rejected → manual review and alert.

### 15.3. Shipment Cancellation

- Shipment not dispatched → cancel succeeds.
- Shipment already dispatched → may need a return flow instead of cancel.
- Provider cannot find reference → unknown outcome requiring reconciliation.
- Duplicate cancel → returns current status.
- Cancellation fee → record financial adjustment per policy.

Test compensation as a real operation against its dependency; never verify only that the coordinator called `voidPayment`.

## 16. JUnit + Spring TestContext: Testing Local Transactions and State Transitions

Unit/in-process integration tests are useful for verifying transition logic without spinning up Kafka for every case. Still, keep scopes distinct:

| Test tier | Dependencies | What it proves |
| --- | --- | --- |
| Unit state machine | Fake repositories/events | Transitions and retry/compensation decisions |
| Spring service integration | Spring context + real PostgreSQL | Transactions, versions, outbox, and constraints |
| Messaging integration | Real Kafka broker + listener container | Publish, consume, duplicates/replay, offset behavior |
| External provider integration | Real HTTP client + WireMock | Request/idempotency/error mapping |
| Full Saga integration | Real boundaries + controlled fake providers | End-to-end workflow and compensation scenarios |
| Production-like system test | Multi-node, broker, proxies, provider sandboxes | Failure/availability in deployed topology |

### Service Transition Test Example

```java
@SpringBootTest
class SagaTransitionIT {

    @Autowired OrderSagaCoordinator coordinator;
    @Autowired SagaRepository sagas;
    @Autowired OutboxRepository outbox;

    @Test
    void shipmentFailure_startsPaymentCompensation() {
        UUID sagaId = UUID.randomUUID();

        // Fixture already persisted Saga in CREATING_SHIPMENT state.
        seedSaga(sagaId, SagaState.CREATING_SHIPMENT);

        coordinator.onShipmentFailed(
            new ShipmentFailed(
                UUID.randomUUID(),
                sagaId,
                "create-shipment",
                "PROVIDER_REJECTED"
            )
        );

        SagaInstance actual = sagas.findById(sagaId).orElseThrow();

        assertThat(actual.getState())
            .isEqualTo(SagaState.COMPENSATING_PAYMENT);

        assertThat(outbox.findByAggregateId(sagaId))
            .extracting(OutboxEvent::eventType)
            .contains("VoidPaymentAuthorization");
    }
}
```

This test only proves Spring service/DB transitions if real PostgreSQL and repositories are configured; it **does not** prove the outbox relay published or the Payment provider voided anything. `seedSaga`, DTOs, and repositories are illustrative fixture/implementation placeholders to replace with real domain code.

## 17. Full Integration: PostgreSQL + Kafka + HTTP Provider Stubs

A core Saga test suite should include:

- PostgreSQL Testcontainers: Saga state, step history, outbox/inbox, and business rows.
- Kafka Testcontainers: commands/results over a real broker.
- WireMock or MockWebServer: simulated payment/shipping providers over real HTTP sockets.
- Spring Boot context: orchestrator, listener containers, repositories, transaction managers, and relay.
- JUnit/Awaitility: wait for final state by `sagaId` without arbitrary sleeps.

### 17.1. Container Setup (Skeleton)

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderSagaCompensationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("saga_it");

    // Add KafkaContainer from pinned Testcontainers version.
    // Kafka image/constructor depends on library version.

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
        // registry.add("payment.base-url", paymentStub::baseUrl);
        // registry.add("shipping.base-url", shippingStub::baseUrl);
    }

    // Inject HTTP client, JdbcTemplate, SagaRepository,
    // KafkaTemplate, listener registry, provider stub probes.
}
```

This is an **illustrative skeleton**, not a runnable class as-is: declare the Kafka container, stub server lifecycles, topics/groups, Flyway migrations, test credentials, and real application properties. Do not leave properties commented out and claim the test uses real Kafka/HTTP.

### 17.2. Sample Test: Shipment Fails, Payment and Inventory Are Compensated

Flow:

1. API creates order and Saga.
2. Inventory listener reserves stock.
3. Payment provider authorizes successfully.
4. Shipping provider returns a permanent error.
5. Orchestrator emits `VoidPaymentAuthorization`.
6. Payment confirms void.
7. Orchestrator emits `ReleaseInventory`.
8. Inventory confirms release.
9. Saga transitions to `COMPENSATED`, order transitions to `CANCELLED` or equivalent.

The test should:

- Use fresh `sagaId`, `orderId`, and `requestId`.
- Stub Payment authorize success and void success.
- Stub Shipping create returning permanent rejection.
- Trigger Saga start via real HTTP API or the selected application command boundary.
- Await `SagaState.COMPENSATED` via Awaitility.
- Query PostgreSQL: order status cancelled, payment step/compensation completed, no active inventory reservation, matching outbox/inbox rows.
- Verify WireMock: authorization called expected times per policy, shipment create called, payment void and compensation requests carry the right idempotency keys.
- Query/consume Kafka if the test claims to verify commands/events through the broker.

### 17.3. JUnit Pseudocode for Outcome Verification

```java
@Test
void shipmentPermanentFailure_compensatesPaymentAndInventory() {
    UUID sagaId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    paymentStub.authorizeSuccessfully();
    paymentStub.voidSuccessfully();
    shippingStub.rejectShipmentPermanently();

    startOrderSaga(orderId, sagaId);

    await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() -> {
            SagaInstance saga = sagaRepository
                .findById(sagaId).orElseThrow();

            assertThat(saga.getState())
                .isEqualTo(SagaState.COMPENSATED);
        });

    assertThat(orderStatus(orderId)).isEqualTo("CANCELLED");
    assertThat(activeReservationCount(sagaId)).isZero();
    assertThat(paymentAuthorizationStatus(sagaId))
        .isEqualTo("VOIDED");

    paymentStub.verifyVoidOnceFor(sagaId);
    shippingStub.verifyCreateOnceFor(sagaId);
}
```

Helpers like `paymentStub`, `shippingStub`, `startOrderSaga`, and query methods are assumed test fixture abstractions. Tests must verify real requests were sent and read back DB state after commit; never mock `PaymentGateway` when the provider HTTP boundary is under test.

## 18. Mandatory Scenario Matrix for Sagas

| Scenario | Given/When | Expected final state | Side effects to assert |
| --- | --- | --- | --- |
| Happy path | All steps succeed | COMPLETED | Inventory reserved, payment authorized, shipment created |
| Inventory rejected | First step rejects | FAILED/CANCELLED | No payment authorization, no shipment |
| Payment declined | Inventory reserved, payment fails permanently | COMPENSATED | Inventory released; no shipment |
| Shipping rejected | Inventory + payment succeed, shipment fails | COMPENSATED | Payment voided; inventory released |
| Shipping timeout, unknown outcome | Provider may have created shipment | RECONCILING/pending | Query provider by idempotency key; no duplicate shipment |
| Compensation transient failure | Void/release returns 503 | COMPENSATING then retry | Never report compensated before compensation ACK |
| Compensation permanent failure | Provider unable to compensate | MANUAL_REVIEW | Alert, audit, and reconciliation |
| Duplicate success event | Same `eventId` arrives twice | State unchanged second time | One business effect |
| Duplicate compensation command | Same key sent again | Compensation result unchanged | Do not release/refund twice |
| Late forward success | Success arrives after compensation started | Reconcile/continue compensating | Never flip mistakenly to COMPLETED |
| Out-of-order events | Older version arrives after newer | State does not regress | Version/sequence invariant |
| Coordinator restart | Crash after DB commit before publish | Saga resumes | Outbox relay republishes command |
| Participant restart | Crash after DB commit before result publish | Saga resumes | Result outbox republishes |
| Concurrent result events | Two transitions at same version | One valid transition wins | Optimistic locking/inbox prevents double commands |

Not every failure-injection scenario must run on every pull request, yet critical scenarios should have regression tests matched to risk and pipeline tier.

## 19. Testing Provider Timeouts, Retries, and Idempotency

### 19.1. Timeout After Provider Success

An essential test for `POST` create shipment:

- WireMock/provider stub records the request with idempotency key K.
- First attempt executes the action on the provider, yet the response is delayed/dropped.
- Client times out; Saga enters `OUTCOME_UNKNOWN`.
- Orchestrator calls the status lookup endpoint for K or retries with the same K.
- Provider returns the previously created shipment reference.
- Saga records only one shipment reference.

Do not stub only 503: 503 is an explicit error response and does not fully simulate the server committing a side effect before the response fails to reach the client.

### 19.2. Idempotency Conflict

Same key K with a different payload must be rejected per contract. Test:

```text
POST /shipments
Idempotency-Key: saga-42:create-shipment
Body: order=O-42, destination=HCM

Retry:
Idempotency-Key: saga-42:create-shipment
Body: order=O-42, destination=HN

Expected:
  conflict / reject
  no second shipment
  alert or contract error
```

Never reuse a key for a new action with a different payload. If a new shipment is desired after a business address change, that is a new attempt/action with explicit semantics, not a blind retry.

### 19.3. Retry Budgets and Compensation Deadlines

A retry policy needs at least:

- Max attempts.
- Backoff with jitter.
- Overall deadline.
- Retryable error classification.
- Stable idempotency key.
- Observable state between attempts.
- Manual escalation upon budget exhaustion.

Tests should use injected clocks/short test profiles to verify transitions rather than waiting for long production timeouts.

## 20. Event Ordering, Concurrency, and Optimistic Locking

A Saga may receive both `PaymentAuthorized` and `PaymentDeclined` due to duplicate/late callbacks or integration bugs. A Saga must never accept both as two independent outcomes.

### Invariants to Verify

- A step cannot be both SUCCEEDED and FAILED on the same attempt.
- `COMPLETED` must not revert to `COMPENSATING` due to a stale event unless a dedicated remediation workflow exists.
- `COMPENSATED` only once all mandatory compensations are confirmed.
- `MANUAL_REVIEW` never automatically resumes forward flow without an operator decision/action.
- Every command/action carries its own idempotency key.
- Saga `version` increments on every durable transition.
- Each `eventId` applies at most once per consumer scope.
- A late success carrying an external side effect must be reconciled, not merely ignored in the DB.

### Concurrent Handlers

Two result events can read `CREATING_SHIPMENT` concurrently and try different transitions. Use optimistic versioning or row locking (`SELECT ... FOR UPDATE`). On an optimistic lock conflict, reload and evaluate the event against the new state. Concurrency tests should run two handlers concurrently with a barrier rather than relying on sleeps to trigger races.

### Ordering in Kafka Does Not Solve Everything

Partition key `sagaId` routes records of the same Saga to one partition and preserves append order in that partition. Even so:

- Provider callbacks can arrive late.
- Retry topics can alter processing order.
- Multiple topics have no global ordering.
- External requests can finish out of dispatch order.
- A consumer can commit its DB transaction slower than the next record if processed asynchronously.

The state machine still needs versions, correlation/causation IDs, and transition validation.

## 21. User-Initiated Cancellation vs. Failure-Triggered Cancellation

A user may click cancel while the Saga is in `AUTHORIZING_PAYMENT` or `CREATING_SHIPMENT`. This races with in-flight forward results.

### Cancellation Protocol

1. Persist the cancellation request and move state to `CANCELLATION_REQUESTED`.
2. Prevent dispatching new forward commands for unstarted steps.
3. For in-flight commands, query/reconcile outcomes before deciding compensation.
4. Compensate completed steps according to the dependency graph.
5. Mark `CANCELLED` only when policy completes; if compensation fails, enter `MANUAL_REVIEW`.

### Race Condition to Test

```text
T0 CreateShipment command sent
T1 User requests cancellation
T2 Saga begins cancellation/reconciliation
T3 Shipping provider returns ShipmentCreated
T4 Saga must cancel/reconcile that shipment
T5 Payment void + inventory release
T6 Mark cancelled only when required actions complete
```

Never simply delete the Saga row at T1; commands and callbacks are still in flight outside the process. Cancellation is another **workflow** that may require compensation, not a `DELETE` row.

## 22. Observability: Tracing a Saga End to End

A Saga needs correlation across services:

| Field | Purpose |
| --- | --- |
| `sagaId` | Identifies the workflow |
| `businessId` | Order/payment/booking domain identity |
| `eventId` | Dedup and trace a specific event |
| `commandId` | Identifies a request to a participant |
| `causationId` | Which event/command caused the current event |
| `correlationId` | Links logs/traces of the same request/workflow |
| `stepName` | Forward/compensation step |
| `attempt` | Retry count |
| `state`/`version` | Current state and optimistic version |
| `providerReference` | Reconciliation handle with external systems |
| `lastErrorCode` | Failure classification without leaking secrets |

### Useful Metrics

- Saga started/completed/compensated/manual-review counts.
- Saga age and time spent in each state.
- Forward step latency/failure/retry counts.
- Compensation success/failure/retry counts.
- Unknown-outcome count.
- Outbox age/unpublished count.
- Inbox duplicate count.
- DLT count.
- Provider idempotency conflict count.
- Count of active reservations/authorizations belonging to old Sagas.

**Never log** tokens, payment card data, provider secrets, or sensitive payloads. Use controlled IDs and sanitized error details.

## 23. Common Mistakes and How to Fix Them

### Mistake 1 — “A Saga rolls back every service like one DB transaction”

No. Sagas commit local transactions and use business compensations. **Fix:** explicitly define each side effect, compensation, and intermediate state.

### Mistake 2 — Deleting the order row frees inventory/payment

No. External systems hold independent state. **Fix:** invoke real release/void/refund via commands/adapters and verify participant state.

### Mistake 3 — Marking COMPENSATED right when writing the command outbox

The command was only persisted durably; the participant has not finished yet. **Fix:** wait for result events/confirmations for every mandatory compensation.

### Mistake 4 — Retrying every exception forever

Permanent validation/business errors do not heal themselves and tie up reservations and payment authorizations. **Fix:** classify errors, enforce retry budgets, deadlines, and manual review.

### Mistake 5 — Assuming timeout means the provider did nothing

The provider may have committed while the response dropped. **Fix:** idempotency keys and reconciliation/status lookup.

### Mistake 6 — Treating compensation as a mathematical inverse

Refunds, booking cancellations, or corrective emails have separate side effects/fees. **Fix:** define business outcomes and audit trails.

### Mistake 7 — Compensating all steps in parallel ignoring dependencies

Releasing inventory before voiding payment or canceling a resource with active dependents can break invariants. **Fix:** model the dependency graph and compensation order.

### Mistake 8 — Skipping duplicate command/event protection

Outbox relays and Kafka consumers can redeliver. **Fix:** inbox/unique `eventId` and action-scoped idempotency keys.

### Mistake 9 — Writing inbox before the effect in a separate transaction

If the effect fails while the inbox marker commits, retries get skipped. **Fix:** inbox + business mutation + result outbox in the same local DB transaction.

### Mistake 10 — Treating late forward success as normal success

A Saga already compensating could acquire a lingering external resource. **Fix:** version/state guards and additional reconciliation/compensation.

### Mistake 11 — Tests only verifying the coordinator called a compensation method

Does not prove HTTP/Kafka/DB participants executed the side effect. **Fix:** Testcontainers + real provider stubs, participant DB readbacks, and request verification.

### Mistake 12 — Using JUnit rollback to clean up an entire Saga

Kafka, Redis, and provider stubs do not roll back with PostgreSQL. **Fix:** isolate resources and clean up by Saga ID/namespace.

### Mistake 13 — Treating one passing happy-path workflow test as proof of all crash windows

No. Happy paths never exercise duplicates, replays, or compensation failures. **Fix:** build a deliberate failure matrix.

### Mistake 14 — Treating DLT as workflow completion

DLT only quarantines the record; business effects may be missing. **Fix:** keep the Saga failed/in manual review with replay/reconciliation procedures.

## 24. Hands-On Exercise: Verifying an Order Saga with Compensation

**Context:** Order service orchestrates Inventory, Payment, and Shipping. Each service owns its own database. Commands/results flow through Kafka. Payment/Shipping providers are invoked via HTTP adapters. Order/Saga database stores state and outbox.

### Task A — Happy Path

**Given:** sufficient stock, payment authorization succeeds, shipping creates shipment.

**When:** client sends `POST /api/orders`.

**Then:**

- Order row and Saga row are durably persisted.
- Inventory reservation is active.
- Payment authorization is active.
- Shipment reference exists.
- Saga is `COMPLETED`, order is `CONFIRMED`.
- Event/outbox IDs and correlation are consistent.

### Task B — Payment Declined

**Given:** inventory reservation succeeded, payment returns permanent decline.

**When:** Saga processes `PaymentDeclined`.

**Then:**

- No shipment created.
- `ReleaseInventory` is executed and confirmed.
- Order is `CANCELLED` or domain failure state.
- Saga is `COMPENSATED` only after `InventoryReleased`.
- Duplicate `PaymentDeclined` does not release stock a second time.

### Task C — Shipping Fails

**Given:** inventory reservation and payment authorization succeeded; shipping returns permanent rejection.

**When:** orchestrator begins compensation.

**Then:**

- Voiding payment authorization is confirmed.
- Afterward, inventory release is confirmed.
- No active shipment exists.
- Saga ends `COMPENSATED` only when both compensations succeed.

### Task D — Timeout with Unknown Outcome

**Given:** Shipping provider receives the create request and creates the shipment, yet the response is lost.

**When:** client times out.

**Then:**

- Saga does not send a second POST with a new key.
- Queries provider by idempotency key/reference.
- Recovers the already-created shipment and advances or compensates per cancellation state.
- Only one shipment is recorded.

### Task E — Compensation Failure

**Given:** Shipping fails; Payment void returns 503 repeatedly or fails permanently.

**When:** retry budget is exhausted.

**Then:**

- Saga remains `MANUAL_REVIEW`, not `COMPENSATED`.
- Inventory is not released yet if ordering requires void before release.
- Alert/audit/error code exists without logging credentials.
- Operator can retry with the same idempotency key or record an audited resolution.

### Task F — Crash / Replay

**Given:** participant committed inventory reservation and inbox marker, yet the result event has not published.

**When:** participant restarts and the outbox relay runs again.

**Then:**

- Result event is published.
- Inventory is not reserved twice.
- Coordinator advances to the right step.
- Outbox row is marked published per relay policy.

### Evidence Sheet

| Boundary | Expected | Evidence |
| --- | --- | --- |
| API → Saga | Workflow created durably | HTTP response + Saga row |
| Saga → broker | Command durable/published | Outbox + Kafka record metadata |
| Participant → DB | Local effect and inbox atomic | DB readback + transaction failure test |
| Participant → provider | Forward/compensation request | WireMock journal / idempotency key |
| Provider → participant | Result/unknown outcome | Response, query/reconciliation |
| Compensation | All mandatory compensations complete | Participant state + Saga step state |
| Crash/replay | No lost intent, no duplicate side effects | Restart, inbox/outbox, and DB assertions |
| Manual review | Failures never marked succeeded | Saga state + alert/audit |

**Completion criteria:** at least one test running the workflow across real boundaries with PostgreSQL/Kafka and socket-level provider stubs; one test proving compensation when a later step fails; one test for duplicates/replays or timeout ambiguity; every `COMPLETED`/`COMPENSATED` conclusion corroborated against real participant state.

## 25. Pre-Merge Review Checklist

- [ ] Does the Saga workflow define an explicit state machine and completion boundary?
- [ ] Is orchestration vs. choreography justified, with correlation and observability?
- [ ] Does each participant have clear local transactions and data ownership?
- [ ] Are business state and outbox intent committed in the same transaction?
- [ ] Are inbox marker, business effect, and result outbox in the same transaction?
- [ ] Does every forward/compensation action carry its own idempotency key?
- [ ] Are timeouts distinguished from provider rejections and handled as unknown outcomes?
- [ ] Are retries bounded with backoff/jitter, deadlines, and error classification?
- [ ] Is compensation defined by business semantics rather than assuming a perfect inverse?
- [ ] Does compensation respect dependency ordering and track partial compensation state?
- [ ] Is `COMPENSATED` set only after every mandatory compensation is confirmed?
- [ ] Do compensation failures have retries, manual review, and alerts?
- [ ] Are late successes and out-of-order events prevented from reverting Saga state?
- [ ] Does optimistic locking/versioning prevent conflicting concurrent transitions?
- [ ] Is DLT treated as failure isolation rather than business success?
- [ ] Does user-initiated Saga cancellation handle in-flight commands?
- [ ] Do tests use real PostgreSQL/Kafka Testcontainers when verifying those boundaries?
- [ ] Are real HTTP provider adapters tested with WireMock/MockWebServer where appropriate?
- [ ] Do tests assert Saga state, participant DB state, outbox/inbox, and external references?
- [ ] Are crash windows after commit / before publish or before ACK covered by regression tests?
- [ ] Does test isolation use dedicated Saga IDs/topics/groups/schemas, never cleaning up while consumers run?
- [ ] Is JUnit's `@Transactional` not mistakenly relied on to roll back broker/provider side effects?
- [ ] Does CI actually discover and run the required tests while keeping sanitized evidence?

## 26. Self-Check Questions

**1. Is a Saga a single ACID transaction across multiple services?** No. It is a sequence of local transactions and compensating actions.

**2. Why does deleting the order row not undo an Inventory reservation?** Because Inventory owns separate state and transactions; a release command must be executed by that participant.

**3. Does compensation always restore the exact initial state?** No. It may incur fees, waiting times, or irreversible side effects; the goal is an acceptable business state.

**4. When is orchestration preferred?** When workflows have multiple steps/branches/compensations needing centralized state and coordination; choreography fits when services react to events with well-controlled dependencies.

**5. Why does each compensation need its own idempotency key?** So retrying a compensation never runs it twice and never collides with the forward action of the same Saga.

**6. Does a timeout after a provider POST prove the request was not processed?** No. The provider may have committed the side effect before the response dropped; idempotency and reconciliation are required.

**7. When can a Saga be marked `COMPENSATED`?** Only after all mandatory compensations have been confirmed by participants per contract, not when commands are merely written to the outbox.

**8. Which dual-write gap does an outbox solve?** It commits business state and publish intent in the same local DB transaction, allowing a relay to publish with retries.

**9. Why must the inbox marker share the transaction with the business mutation?** If the marker commits while the mutation rolls back, replays get skipped and the effect is lost.

**10. Does keying Kafka by `sagaId` eliminate all out-of-order events?** No. It preserves order within one partition log; retry topics, external callbacks, and multiple topics can still deliver late events.

**11. What happens if compensation fails permanently?** The Saga needs `MANUAL_REVIEW`, alerts, audits, and operator/reconciliation procedures; never pretend it is `COMPENSATED`.

**12. Does DLT mean business success?** No. It only means the record was quarantined; the business effect may not have happened.

**13. Why test late forward successes during compensation?** A provider may report success after a timeout; without reconciliation, a lingering resource may survive after the Saga thinks it cancelled.

**14. Does `@Transactional` on JUnit roll back HTTP/Kafka/provider side effects?** No. Those resources/threads/processes have independent transactions and lifecycles.

**15. Does a happy-path test prove compensation works?** No. Failures must be triggered at each step and participant state asserted after compensation.

**16. Is verifying the coordinator called `voidPayment()` enough?** No. You must prove the HTTP/provider action executed, its result was persisted, and the Saga transitioned properly.

**17. Why does a Saga need optimistic versioning?** To prevent concurrent handlers from transitioning from the same stale state and emitting conflicting commands.

**18. Is asserting the Saga row is `COMPENSATED` sufficient?** No. Check that the reservation was released, payment authorization was voided/refunded, and participant states match expectations.

**19. If a notification email was sent before the Saga failed, can it be undone?** No. A follow-up notice or support handling can be triggered, but the delivered email cannot be erased.

**20. What is the single most important question when designing a Saga?** For every step and every failure window: **what state already committed, what side effect may have occurred, how do we verify the outcome, and which compensation returns the workflow to a safe business state?**

**Conclusion:** Sagas coordinate multiple local transactions and use compensating actions to converge when distributed workflows fail. Sound designs combine durable state machines, outbox/inbox, per-action idempotency, bounded retries, reconciliation for unknown timeouts, and manual review when automatic compensation fails. Integration tests must trigger faults at real boundaries using PostgreSQL/Kafka Testcontainers and controlled provider stubs, then read back every participant's state. Declare a Saga `COMPENSATED` only once mandatory compensations are confirmed; declare it `COMPLETED` only once every success condition is confirmed.
