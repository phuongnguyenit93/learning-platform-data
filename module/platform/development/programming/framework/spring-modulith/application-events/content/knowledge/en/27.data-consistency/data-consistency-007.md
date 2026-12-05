# Cross-module invariants

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules exchange business outcomes without directly calling each other's implementations. When a business rule spans multiple modules, the main challenge is keeping the whole system in a valid state even though each module has its own data, transactions, and deployment lifecycle.

A **cross-module invariant** is a business condition that must hold across data belonging to two or more modules. For example: reserved stock must not exceed sellable inventory; an order may be shipped only after payment is confirmed; total refunded amount must not exceed captured amount. Application events propagate outcomes and trigger subsequent steps, but events themselves do not create an atomic transaction across modules.

To protect an invariant, first identify which module has authority to decide that condition. Then select the appropriate mechanism: local transactions at the data owner, reservations, controlled commands, sagas/process managers, outbox/inbox, or a reconciliation workflow. A solid design clarifies which temporary states are allowed to exist, which final states must be reached, and how to recover when a step fails.

## 1. What is an invariant and why do module boundaries matter?

An invariant is a condition that must always remain true within the scope defined by the business. Inside a single aggregate, such as order quantity greater than 0 or non-negative balance, the invariant can be checked and enforced inside one transaction of the module owning that aggregate.

When data spans multiple modules, a standard database transaction cannot automatically guarantee all changes commit together. Suppose the Order module creates an order, Inventory reserves stock, and Payment captures funds. Each module can commit or fail independently. If Order saved the order while Inventory failed to reserve stock, the system may temporarily have an order not yet eligible for further processing.

Distinguish two categories of conditions:

- **Local invariant:** must hold immediately inside the data-owning module's transaction. For example, an inventory line must never drop below zero.
- **Cross-module invariant:** involves multiple modules and may require a coordinated workflow to reach the final state. For example, an order is completed only after stock is reserved and payment is confirmed.

Not every temporary state is an error. An order in PENDING_PAYMENT can be valid while waiting on a payment gateway. What must be defined is which temporary states are permitted by the business, the maximum wait duration, and what must happen if the workflow cannot proceed.

## 2. Identifying the module that owns the invariant

Each business dataset needs an owning module authorized to mutate it and enforce its rules. Other modules may request an action or subscribe to outcome events, but must not write directly to the owning module's internal data store.

Examples:

| Invariant | Owning decision module | How other modules interact |
|---|---|---|
| Available inventory is non-negative | Inventory | ReserveInventory command, InventoryReserved event |
| Payment is not captured twice | Payment | CapturePayment command, PaymentCaptured event |
| Order completes only when all conditions are met | Order or Order Process Manager | Outcome events from Inventory, Payment, Shipping |
| Refunded amount does not exceed captured amount | Payment | RefundPayment command, PaymentRefunded event |
| Customer credit limit | Credit | AuthorizeCredit command, CreditAuthorized event |

The module owning an invariant must check the condition at write time inside its own transaction. Do not check only in the calling module before sending a command, because state can change between the check and when the target module executes the action.

For example, Order reads that 2 units are in stock and sends a request to reserve 2 units. Meanwhile another order may reserve all remaining stock. Inventory must re-check and update stock atomically upon receiving the command.

A process manager orchestrates the overall workflow without owning every local invariant. It decides which step can proceed based on received outcomes; Inventory remains responsible for preventing over-reservation, and Payment remains responsible for preventing duplicate captures.

## 3. Distinguishing strong consistency and eventual consistency

Strong consistency means reads observe committed state according to the consistency model the system promises. Within a single transaction in one database, constraints, locks, or conditional updates can enforce local invariants.

Eventual consistency allows replicas or related modules to update at different times. Once messages are processed successfully and no unresolved errors remain, related data converges to a consistent state under business rules.

| Criterion | Strong consistency within owning boundary | Eventual consistency across modules |
|---|---|---|
| Guarantee scope | One transaction or synchronous coordination mechanism | Multiple independent transactions |
| Observability of temporary state | Bounded by the transaction | Pending or unsynchronized states may be visible |
| Latency | Typically tied to the active transaction | May include event, queue, and retry latency |
| Error handling | Local transaction rollback | Retries, timeouts, compensation, and reconciliation |
| Best suited for | Invariants that must never be violated at write time | Workflows accepting controlled intermediate states |

Eventual consistency does not mean ignoring invariants. It means designing workflows so cross-module invariants are protected across the full lifecycle, including temporary states and failure handling.

If the business cannot allow any window in which a condition is violated, place decision authority inside a boundary capable of enforcing the condition atomically. This may require a single owning module, a transaction coordinator, or a controlled synchronous operation. Never assume emitting events and waiting for modules to self-update yields strong consistency.

## 4. Classifying invariants by strictness

Before choosing an architecture, ask what happens if the condition is temporarily false.

**Strict safety invariant:** violation causes financial loss, overselling, unauthorized access, or irreversible business recording. The condition must be enforced in the owning module before committing side effects. For example, Inventory must never confirm a reservation if available quantity is insufficient.

**Convergent invariant:** the system can display PENDING or PROCESSING for a bounded period. For example, Order waits for PaymentCaptured before transitioning to PAID. A saga can coordinate and compensate if payment is declined.

**Policy or soft-limit invariant:** the system can tolerate short-lived drift provided it is detected and corrected. For example, a dashboard summarizing order counts across modules may update a few seconds late. These are typically read models or projections, not authoritative business decision sources.

Do not apply the same strategy to every invariant. A lagging analytics dashboard can accept eventual consistency; account balances or committed sellable stock require tighter control.

## 5. Example: enforcing a non-negative inventory invariant

Suppose Inventory manages sellable quantity per SKU. Two concurrent orders each request to reserve 4 units when only 5 remain. If both transactions read 5 before writing, an uncontrolled read-then-write implementation could reserve 8 units total.

Enforce the condition directly inside Inventory with a conditional update:

~~~sql
UPDATE inventory_item
SET available_quantity = available_quantity - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_quantity >= :quantity;
~~~

After the statement, inspect the updated row count:

- One row updated: reservation succeeded.
- Zero rows updated: either the SKU does not exist or available quantity is insufficient; the module must distinguish both cases per business rules.

The quantity condition and subtraction execute in the same SQL statement, preventing two concurrent requests from consuming more stock than is available. Alternatives include optimistic locking with a version column or appropriate row locking; the choice depends on the database and access pattern.

Do not let Order read the inventory table directly and decide to subtract stock. Doing so both violates module boundaries and introduces race conditions because Order does not control concurrent transactions updating stock.

## 6. Reservations instead of holding locks prematurely

For long-running workflows, avoid holding resources via an open database transaction while waiting on Payment or Shipping. Instead, the resource-owning module can create a time-bounded reservation.

A reservation typically includes:

- unique reservationId;
- business key such as orderId;
- SKU and quantity;
- status: RESERVED, CONFIRMED, RELEASED, or EXPIRED;
- creation timestamp and expiration deadline;
- commandId or idempotency key to prevent duplicate operations.

Example flow:

~~~mermaid
sequenceDiagram
    participant O as Order process manager
    participant I as Inventory
    participant P as Payment
    O->>I: ReserveInventory command
    I->>I: Check and reserve quantity in transaction
    I-->>O: InventoryReserved event
    O->>P: CapturePayment command
    P-->>O: PaymentCaptured event
    O->>I: ConfirmReservation command
    I->>I: Transition reservation to CONFIRMED
    I-->>O: ReservationConfirmed event
~~~

If Payment is declined or times out unrecoverably, the process manager can send a ReleaseReservation command. If the process manager fails to send confirm or release, the reservation expires per Inventory's policy and is released by a periodic job.

Reservations should be managed inside the resource-owning module. Order only knows the reservationId and status published via events. Never let Order directly update Inventory's reservation table.

## 7. Sagas and process managers coordinating cross-module invariants

A saga splits a large workflow into local transactions. Each module executes one step and emits an outcome event. A process manager reads events, inspects saga state, and dispatches the next command.

Order placement example:

1. Order receives the request and creates the order in PENDING status.
2. The process manager sends a ReserveInventory command.
3. Inventory checks stock and emits InventoryReserved or InventoryRejected.
4. Once stock is reserved, the process manager sends a CapturePayment command.
5. Payment emits PaymentCaptured or PaymentDeclined.
6. Upon payment success, the process manager requests confirming the reservation and creating a shipment.
7. Once final conditions are confirmed, Order transitions to completed.
8. If any step fails, the process manager coordinates appropriate compensating actions.

~~~mermaid
flowchart TD
    A["Order PENDING"] --> B["Reserve inventory"]
    B --> C{"Inventory result"}
    C -->|Reserved| D["Capture payment"]
    C -->|Rejected| X["Reject order"]
    D --> E{"Payment result"}
    E -->|Captured| F["Confirm reservation / arrange shipment"]
    E -->|Declined| G["Release reservation"]
    F --> H{"Fulfillment result"}
    H -->|Success| I["Order COMPLETED"]
    H -->|Failure| J["Refund payment"]
    J --> G
~~~

A saga does not roll back already-committed transactions in other modules. Compensation is a new business action, such as refunding payment or releasing a reservation. Compensation itself can fail and also requires retries, idempotency, timeouts, and manual intervention workflows.

Do not mark Order COMPLETED immediately upon dispatching the final command. Wait for confirmation events from the responsible modules. While waiting, the saga state must clearly indicate which step is pending.

## 8. Publishing events durably with a transactional outbox

A common risk is that a module updates data successfully, yet the event is never sent. For example, Inventory deducts available stock, and then the process crashes before emitting InventoryReserved. The process manager never learns stock was reserved and may time out or issue conflicting requests.

A transactional outbox writes the business change and the outbound event in the same transaction inside the owning module:

~~~sql
BEGIN;

UPDATE inventory_item
SET available_quantity = available_quantity - :quantity
WHERE sku = :sku
  AND available_quantity >= :quantity;

INSERT INTO inventory_reservation (
    reservation_id,
    order_id,
    sku,
    quantity,
    status
) VALUES (
    :reservation_id,
    :order_id,
    :sku,
    :quantity,
    'RESERVED'
);

INSERT INTO event_outbox (
    event_id,
    event_type,
    aggregate_id,
    payload,
    created_at
) VALUES (
    :event_id,
    'InventoryReserved',
    :order_id,
    :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

This is an illustrative structural example; the application must check the updated row count before creating the reservation and outbox record. All operations belong to the same transaction. If the invariant fails, the transaction neither creates a successful reservation nor emits InventoryReserved.

A dispatcher reads the outbox and sends events after commit. Upon transport confirmation, the dispatcher marks the record sent. If the process crashes after the broker accepts the event but before the record is marked sent, the event may be resent. Consumers must therefore remain idempotent.

In Spring Modulith, the Event Publication Registry tracks publications to transactional listeners. The registry helps detect incomplete publications and recover them per persistence configuration. It has a distinct role from a transactional outbox for integration messaging; understand which adapters and publication stores are in use so registry status is not mistaken for external consumer business completion.

## 9. Inbox and duplicate suppression

Events or commands can be redelivered due to retries, broker redelivery, process restarts, or lost acknowledgements. If a consumer handles the same event multiple times without deduplication, side effects can repeat: reserving stock twice, issuing two payment captures, or creating multiple shipments.

An inbox records identifiers of already-processed messages. A simple table:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(120) NOT NULL,
    message_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Within the same transaction, the consumer inserts messageId into the inbox and updates business data. The unique constraint prevents processing the same message twice for the same consumer. If the row already exists, the consumer detects a duplicate and skips repeating side effects.

For commands, use commandId as the idempotency key. For events, use eventId. Never generate a fresh ID on each retry of the same message.

If a consumer calls an external API outside the database transaction, an inbox alone cannot protect external side effects. Pass an idempotency key if the API supports it, persist operation status, and reconcile outcomes on timeout. For example, if a payment gateway captured funds but the response was lost, Payment must query transaction status by idempotency key before issuing another capture.

## 10. Controlling race conditions and concurrent updates

Cross-module invariants are broken more often by concurrent operations than by sequential flows. Two events may arrive simultaneously, two process manager instances may read the same saga state, or a stale command may be handled after the workflow has advanced.

Common mechanisms:

- **Optimistic locking:** use a version column to detect two transactions modifying the same saga or aggregate.
- **Pessimistic locking:** lock records when operations must be serialized within a small scope.
- **Unique constraint:** protect business keys or idempotency keys against duplicate records.
- **Conditional update:** embed the invariant condition directly inside the update statement.
- **Sequence/version in events:** help consumers ignore or quarantine stale events.
- **Single writer:** route all mutations for an aggregate to a sequential owner when required by business rules.

Example of optimistic locking for saga state:

~~~sql
UPDATE order_saga
SET state = :next_state,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE saga_id = :saga_id
  AND version = :expected_version;
~~~

If zero rows are updated, another transaction modified the saga or the version no longer matches. The process manager must reload state and re-evaluate the event against the current state rather than issuing commands from stale data.

Do not use distributed locks as the default choice for every invariant. Distributed locks introduce timeouts, leases, failure modes, and operational overhead. Whenever an invariant can be protected by local transactions or constraints in the owning module, that approach is simpler and more reliable.

## 11. Read models and unsynchronized display data

A module can build a read model from events across multiple modules for querying. For example, Order Summary displays order, payment, and shipment statuses. Projections can lag behind data sources because events take time to publish and process.

Read models serve observation and querying; they must not become the decision authority for invariants when data can be stale. If a user clicks pay based on stale UI state, Payment must still check actual transaction state. If the UI shows stock available, Inventory must still re-verify stock when reserving.

Display unsynchronized states explicitly, such as PENDING, PROCESSING, or LAST_UPDATED_AT. For operations needing the latest confirmation, provide a status query against the owning module or a verification command carrying a correlation ID.

Do not let an aggregated projection write backward into source modules. Projections can be rebuilt from events or source data; business mutation authority stays with the owning module.

## 12. Timeouts, retries, and compensation

Every cross-module step needs a business timeout. A timeout does not automatically mean the step failed; sometimes the handler succeeded while the response event was delayed or lost. Before issuing a new command, the process manager must determine the status of the pending step.

A handling policy may include:

1. Retry with the same commandId if the failure is transient and the handler is idempotent.
2. Query the owning module's status if the previous attempt's outcome is unknown.
3. Transition to compensation when the business workflow cannot continue.
4. Escalate to manual review if state cannot be determined safely.
5. Record events, commands, attempts, deadlines, and outcomes for investigation.

Compensation should be designed as an independent workflow. For instance, when shipment fails after Payment captured funds, the process manager requests a refund. If the refund succeeds, proceed to release the reservation; if the refund fails, keep the saga in COMPENSATING state and retry or escalate to manual review.

Do not delete events or incomplete publications just to clear backlog. Before replaying, verify the event is still valid, side effects are idempotent, and receiving modules are ready.

## 13. Reconciliation to detect prolonged drift

Retries do not fix every discrepancy. Messages may have been misconfigured, legacy data may have been imported out-of-band, or a bug may have caused a workflow to skip an event. Reconciliation compares state across modules or with external systems to detect and resolve drift.

Examples of reconciliation checks:

- An Order stuck waiting for Payment past its deadline with no valid pending command.
- Payment captured while Order remains in PENDING_PAYMENT.
- Reservation expired while Order still believes stock is reserved.
- Cumulative refunded amount exceeding captured amount.
- Outbox containing old unsent records or consumer inbox containing stuck messages.

Reconciliation should read data through published APIs, event projections, or reports exposed by owning modules. When discrepancies are found, record a reconciliation code, timestamp, both observed states, and recommended action. Issue state-repair commands only after clearly confirming business rules and idempotency of the action.

Do not auto-repair every discrepancy by writing directly into another module's database. Reconciliation detects and coordinates remediation; the owning module still executes mutations and emits outcome events.

## 14. Observing cross-module invariants and workflows

To verify invariants remain protected, monitor both local state and cross-module progress.

Recommended signals:

- Saga counts by state and age of the oldest active saga.
- Reservation counts in RESERVED, CONFIRMED, RELEASED, and EXPIRED states.
- Pending, retried, and max-attempt-exceeded commands.
- Outbox backlog and age of the oldest unsent record.
- Incomplete publications in the Event Publication Registry.
- Count of deduplicated events/commands dropped.
- Late or out-of-order event counts.
- Failed compensations and reconciliation mismatches.
- Elapsed time from command to result event.

Structured logs should include sagaId, eventId, commandId, aggregateId, correlationId, prior/next state, and transition reason. Avoid putting high-cardinality identifiers into metric tags; use logs and traces for detailed drill-down. Never log sensitive payloads.

Tie alerts to business deadlines and risk levels. For example, a reservation nearing expiration while payment lacks an outcome requires different monitoring from a read model lagging by a few seconds.

## 15. Testing cross-module invariants

Tests must prove invariants hold across normal, concurrent, and failure paths. Unit tests per module alone are insufficient to prove the full cross-module workflow behaves correctly.

Scenarios to include:

1. **Inventory concurrent reserve:** two concurrent requests cannot reserve more than available stock.
2. **Payment duplicate command:** the same commandId never charges twice.
3. **Outbox atomicity:** rolling back a transaction emits no event for uncommitted changes.
4. **Publish retry:** redelivered events produce no duplicate consumer side effects.
5. **Saga happy path:** outcome events drive the right commands and final state.
6. **Step rejection:** when one module rejects, the process manager issues the right compensating commands.
7. **Timeout ambiguity:** late results do not cause the process manager to issue conflicting actions.
8. **Compensation failure:** the saga retains an explicit state and can resume after retry or manual review.
9. **Out-of-order event:** out-of-order events never break invariants.
10. **Restart recovery:** outbox, inbox, publications, and saga state resume cleanly after restart.
11. **Read model lag:** writes still validate invariants in the owning module even while projections lag.
12. **Reconciliation:** detects an intentionally induced discrepancy in test.

With Spring Modulith, module boundary checks verify modules do not depend on each other's internal implementations. Integration tests should verify transactions, listeners, the Event Publication Registry, and adapters under realistic configuration. For concurrency-sensitive invariants, use a real database and transactions in the test environment; mocked repositories cannot prove locks or conditional updates take effect.

## 16. Process for designing cross-module invariants

When introducing a multi-module workflow, follow this order:

1. List business conditions that must hold and classify invariants as local, cross-module, strict, or convergent.
2. Assign the module owning each dataset and invariant decision authority.
3. Define allowed intermediate states, deadlines, and desired final states.
4. Design outcome events and action commands; give every message a stable ID.
5. Enforce local invariants via transactions, constraints, conditional updates, or locking in the owning module.
6. Use reservations when resources must be held while waiting on other steps.
7. Use a saga/process manager to coordinate subsequent commands and compensations.
8. Write state transitions together with outbox records in one transaction; use an inbox to prevent duplicate processing.
9. Define timeouts, retries, late-event handling, reconciliation, and manual review procedures.
10. Monitor backlog, saga age, reservations, compensations, and discrepancies.
11. Test concurrency, crashes, redeliveries, restarts, and failure branches.

Cross-module invariants stay protected when every module retains control over its own data and a process manager coordinates outcomes through explicit contracts. Local transactions protect conditions at the owner; reservations hold resources with bounded lifetimes; outbox/inbox make delivery recoverable; sagas and compensations guide workflows to valid final states. Combined with timeouts, reconciliation, observability, and failure testing, a system can tolerate inter-module lag while keeping business correctness under control.
