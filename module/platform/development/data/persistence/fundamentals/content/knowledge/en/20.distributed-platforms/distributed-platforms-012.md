# Boundaries Between Distributed Transactions, Compensation, and Business Workflows

In the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a Java system rarely writes to only one database. Placing an order may require reserving inventory, charging payment, creating a shipment, and emitting events—each owned by a separate service and data store. When steps cross network boundaries, a local transaction's "all succeed or nothing happens" promise **does not automatically extend** across the entire workflow.

Three concepts must be kept distinct:

- **Distributed transaction:** a mechanism coordinating multiple resources to achieve one atomic commit under a specific protocol, such as two-phase commit (2PC/XA).
- **Compensation:** a **new business action** executed to offset the effect of an already-committed step; not a database "undo" button.
- **Distributed business workflow:** a sequence of states, decisions, timeouts, retries, messages, and error-handling rules reaching a final outcome; typically implemented via sagas, workflow orchestrators, or choreography.

The goal is to recognize the **guarantee boundaries of each option**, design steps that recover cleanly from failures, and use SQL/Java to protect correctness without assuming networks, brokers, or partners always respond.

## 1. An Order Does Not Live Inside One Single Transaction

Suppose a customer orders a product and selects delivery:

```text
Client
  |
  v
Order Service ----(1)----> Order DB
  |
  +----(2)-------------> Inventory Service ---> Inventory DB
  |
  +----(3)-------------> Payment Service -----> Payment DB/Provider
  |
  +----(4)-------------> Shipping Service ----> Shipping DB/Partner
  |
  +----(5)-------------> Notification Service
```

When Order Service runs `COMMIT` on Order DB, that transaction covers only changes controlled by the **Order DB transaction manager**. It does not automatically commit or roll back a payment captured at a payment gateway, stock in another service, or a parcel handed to a carrier.

Example:

1. Order DB saves the order in state `PENDING` and commits.
2. Inventory Service reserves stock and commits Inventory DB.
3. Payment Service charges the payment successfully.
4. Shipping Service rejects the shipment because the address is unsupported.

At this point, **real changes have already occurred and committed**. Calling `rollback()` on Order Service's JDBC connection cannot undo them. The system must pick a business action: adjust the address, select another carrier, cancel the order, refund payment, release stock, or escalate to manual review.

**A successful HTTP call is not a global commit**, and an HTTP timeout is not proof the receiving system rolled back. Distinguish *what actually happened* from *the response the caller observed*.

## 2. Boundaries of Local ACID vs. Cross-Service Consistency

An ACID transaction on one database can protect multiple tables in one commit:

```sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'BOOK-1'
  AND available >= 1;
-- Application must verify exactly 1 row was updated.

INSERT INTO reservations(request_id, sku, quantity)
VALUES ('3d5da63b-9a45-4ee9-b640-873d489ba128', 'BOOK-1', 1);

COMMIT;
```

If the transaction rolls back, neither inventory nor the reservation commits. The database handles locks, condition checks, WAL/recovery, and durability within its boundary.

Once the next step calls a Payment Service with a different database, that transaction has **ended**. Holding an Order DB connection and transaction open while waiting on Payment Service **does not put Payment DB inside the same transaction**—it only holds locks, drains connection pools, and invites timeouts.

| Boundary | What can be promised when properly implemented? | What is NOT implicitly promised? |
| --- | --- | --- |
| One conditional SQL statement | Updates matching rows atomically per DBMS | External APIs are also updated |
| One DB transaction | Tables/changes within the transaction commit or roll back per config | Commits on other DBs form one atomic action |
| Message broker ACK | Broker confirms per configured send/receive contract | Consumers finished business logic and committed their DBs |
| HTTP 2xx from external service | Partner confirms per API contract | Caller's DB also committed, or duplicates are impossible |
| Completed Saga | Business steps reached a terminal state per workflow | Steps ran as a single ACID transaction |

When requirements say "ordering must be consistent," clarify **which invariants must always hold**, which may temporarily diverge mid-processing, and which intermediate states may be exposed.

## 3. Atomic Distributed Transactions: What Does 2PC/XA Do?

**Two-phase commit (2PC)** lets a coordinator align resources capable of participating in distributed transactions. Conceptual view:

```text
                  Transaction Coordinator
                       /           \
                      /             \
               Database A        Database B

Phase 1 - PREPARE:
  Coordinator asks each participant if it can commit.
  Participant persists prepared state and replies YES/NO.

Phase 2 - DECIDE:
  All YES     -> coordinator logs COMMIT decision,
                 instructs every participant to commit.
  Any NO/err  -> decides ROLLBACK per protocol.
```

In Java, XA can be used via a JTA/XA-capable transaction manager and compatible `XAResource`s. However, **not every database, message broker, driver, or HTTP API is an XA participant**. An external payment gateway does not become an XA resource just because the app adds `@Transactional`.

### When Is 2PC Valuable?

For resources that **all support the protocol** when strong atomic commit is needed, 2PC is worth evaluating. Yet account for:

- **Lock duration and prepared state:** participants may hold locks/resources while waiting on coordinator decisions.
- **Blocking potential:** in classic 2PC, if the coordinator becomes unavailable post-prepare, participants enter an *in-doubt* state waiting for recovery/decision rather than guessing.
- **Round-trip and durable logging cost:** latency and throughput reflect multi-node coordination.
- **Recovery operations:** monitor and resolve stale prepared transactions; understand coordinator recovery mechanics.
- **Scope:** atomic commit does not cover sending emails, physical shipping, fixing logic bugs, or handling partner business rejections.

**2PC does not mean "every service observes data at the exact same instant."** Atomic commit and read/serializability guarantees must be evaluated separately per protocol and configuration.

### Does 2PC Replace Sagas?

Do not treat 2PC and sagas as two interchangeable switches for the same problem. 2PC coordinates **commits across supporting technical resources**. Sagas split long processes into **committed local transactions** and business-meaningful compensations. Many actions—dispatching parcels, charging via external providers, or sending notifications—cannot join 2PC at all.

## 4. Saga: A Sequence of Compensatable Local Transactions

A **Saga** breaks a workflow into steps `T1, T2, T3...`. Each step runs a local transaction and may pair with a compensating action `C1, C2, C3...` if the workflow cannot continue.

```text
Forward flow:
  T1: Create order PENDING
      |
  T2: Reserve inventory
      |
  T3: Charge payment
      |
  T4: Create shipment
      |
      v
  COMPLETED

If T4 fails:
  C3: Refund payment per payment rules
      |
  C2: Release held inventory
      |
  C1: Mark order CANCELLED/COMPENSATED
```

The diagram shows an **example compensation policy**, not a rule that all domains always compensate in reverse order. Actual ordering depends on side effects, irreversibility, and step repeatability.

In a saga, between T2 and T3 there exists a state where **stock is reserved while payment has not yet succeeded**. This is an **intentional valid intermediate state**, not an ACID violation. Designers must answer: how long are holds kept, can holds be canceled, and what happens if payment succeeds after a hold expires?

### What Does a Saga Guarantee and Not Guarantee?

A properly designed saga can:

1. Span multiple systems without holding global database locks open.
2. Durably save progress to recover from crashes.
3. Detect retries/duplicates via step IDs and idempotency keys.
4. Apply bounded compensations or escalate to manual intervention.

A saga **does not automatically guarantee** atomic visibility, isolation equivalent to one DB transaction, or restoration of the exact original state. Compensation paths can also fail or lose ACKs. Systems must handle **failures of the compensating action itself**.

## 5. Compensation Is Not Technical Rollback

An uncommitted transaction can be rolled back in the database. By contrast, an **already-committed** local transaction cannot be rewound merely by calling `rollback()` from another service.

For example, Payment Service recorded a 500,000 VND charge. "Compensating" via **refund** usually creates a new financial transaction with its own ID, potentially incurring fees, delays, or approvals. It **does not erase** the original charge from accounting history.

| Completed step | Usable compensation | Why it is not a perfect reversal |
| --- | --- | --- |
| Time-limited inventory hold | Cancel/release reservation | Stock may already be allocated or the hold may have expired |
| Balance debit / payment charge | Refund/reversal per provider contract | Fees, FX differences, settlement delays, legal limits |
| Shipment created before handoff | Cancel shipment | Carrier may have ingested it and billed fees |
| Parcel handed to carrier | Request return/recall | Cannot guarantee erasing physical transit traces |
| Send email/SMS | Send follow-up correction | Cannot "un-read" a message already seen by the user |
| Grant access rights | Revoke access | Data already downloaded cannot necessarily be clawed back |

Therefore:

- **Compensation is a business action** that may require validation, fee rules, history, and auditing.
- **Compensation may achieve business equivalence**, not bit-for-bit state restoration.
- **Not every step is compensatable.** For irreversible actions, delay those steps, allow manual-intervention states, or reorder the workflow.
- **Never silently delete history** of completed steps to pretend they never happened.

This clarifies responsibility boundaries: domain/application layers decide **what counts as valid compensation**, while persistence adapters save changes via local transactions.

## 6. Designing Workflow States So Users and Systems Agree on Outcomes

Workflows need an **explicit state model**, not just chained API calls. For example:

```text
          [RESERVE_PENDING]
                |
          inventory reserved
                v
          [PAYMENT_PENDING]
                |
           payment charged
                v
          [SHIPMENT_PENDING]
                |
          shipping accepted
                v
           [COMPLETED]

Failure branches:
  RESERVE_PENDING --rejected--> [REJECTED]
  PAYMENT_PENDING --rejected--> [RELEASE_PENDING]
  SHIPMENT_PENDING --failed--> [REFUND_PENDING]
  REFUND_PENDING --refunded--> [RELEASE_PENDING]
  RELEASE_PENDING --released--> [COMPENSATED]

If compensation cannot be confirmed:
  [..._PENDING] --> [NEEDS_REVIEW] or continue waiting/reconciling
```

`COMPLETED` or `COMPENSATED` are **workflow terminal states**, distinct from individual database `COMMIT`s. One order may pass through many local commits before reaching either terminal state.

Build a **valid state-transition table**:

| Current state | Authoritative event/outcome | Next state | Next action |
| --- | --- | --- | --- |
| `RESERVE_PENDING` | Inventory confirms reserved | `PAYMENT_PENDING` | Emit charge command with stable ID |
| `RESERVE_PENDING` | Inventory rejects | `REJECTED` | Close workflow, notify user |
| `PAYMENT_PENDING` | Payment confirms charged | `SHIPMENT_PENDING` | Emit create-shipment command |
| `PAYMENT_PENDING` | Payment definitively declines | `RELEASE_PENDING` | Emit release-inventory command |
| `SHIPMENT_PENDING` | Shipping confirms accepted | `COMPLETED` | Finalize order and emit result |
| `SHIPMENT_PENDING` | Shipping definitively rejects | `REFUND_PENDING` | Initiate refund |
| `REFUND_PENDING` | Refund completed | `RELEASE_PENDING` | Release inventory |
| `RELEASE_PENDING` | Inventory released | `COMPENSATED` | Close workflow with audit record |
| Any applicable pending step | Indeterminate outcome | Stay pending or `NEEDS_REVIEW` | Reconcile; do not assume failure |

For intermediate states, return HTTP `202 Accepted` with an `operationId` and status-query endpoint; never claim "final success" just because Order DB wrote `PAYMENT_PENDING`.

### Do Not Confuse Workflow State with Local Transaction State

A state committed in Order DB reflects **what Order Service knows and recorded**, not always the freshest truth across all systems. For instance, `PAYMENT_PENDING` can persist after the provider charged the card if the reply dropped. Pending states therefore need **reconciliation**, not just a timer that assumes failure.

## 7. Orchestration and Choreography Are Two Saga Coordination Styles

### 7.1. Orchestration: One Coordinator Drives Progress

With orchestration, one component tracks state and issues commands:

```text
               Order Saga Orchestrator
                    |       ^ event
          command   |       |
                    v       |
             Inventory Service
                    |       ^ event
          command   |       |
                    v       |
               Payment Service
                    |       ^ event
          command   |       |
                    v       |
              Shipping Service
```

Advantages:

- Single place showing **overall state**, timeouts, sequencing, and compensation policy.
- Easy to answer "which step is this order on?" and expose tracking endpoints.
- Simpler to version workflows and test as a state machine.

Risks:

- The coordinator can become a bottleneck if lacking partitioning/scalability.
- Needs **durable state storage**, post-commit command emission without drops, and safeguards against two workers driving one saga concurrently.
- The coordinator must never believe it can roll back participants via its own JDBC calls.

An orchestrator can be Java code with state tables in a database, or a dedicated workflow engine. Pick tools based on retry, timer, observability, load, operability, and abstraction fit for the team.

### 7.2. Choreography: Services React to Events

With choreography, no single central coordinator is required:

```text
OrderCreated
    |
    v
Inventory Service --> InventoryReserved
                             |
                             v
                       Payment Service --> PaymentCharged
                                              |
                                              v
                                        Shipping Service
```

The advantage is services reacting within their own boundaries with less direct coupling. However, as flows gain error and compensation branches, workflow logic can **scatter across consumers**, making it hard to tell who owns a stuck order.

Comparison:

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Where overall flow is defined | Usually centralized in coordinator/workflow | Distributed across event handlers |
| Adding complex compensation branches | Usually easier to observe and steer | Risks implicit event dependencies and cycles |
| Service autonomy | Services execute commands and publish outcomes | Services proactively react per event contracts |
| Monitoring a workflow | Follow coordinator state directly | Requires correlation IDs, traces, and aggregated projections |
| Crash reliability | Still needs outbox/inbox and durable state | Also needs outbox/inbox and deduplication |

Neither style removes local transactions, idempotency, retries, or reconciliation. Organizations often blend both: orchestrate core workflows while emitting secondary notifications via events.

## 8. TCC: Try–Confirm–Cancel When Resources Support Reservations

**Try–Confirm–Cancel (TCC)** is another coordination pattern, often suited to domains with **temporary resource holds**:

1. **Try:** verify eligibility and reserve required capacity, e.g., hold 2 seats for 10 minutes.
2. **Confirm:** confirm consumption of reserved capacity once other steps pass.
3. **Cancel:** release reserved capacity if the workflow aborts.

```text
Seat Service: Try(orderId, seatIds) ---> HELD, expiresAt
Payment:      Authorize(orderId)    ---> AUTHORIZED
Seat Service: Confirm(orderId)      ---> CONFIRMED
Payment:      Capture(orderId)      ---> CAPTURED

If unable to confirm:
  Cancel hold / void authorization per actual state
```

These steps **remain separate operations**; designs must handle holds expiring before confirm, capture succeeding with a lost ACK, or cancel arriving before try due to retries/reordering. Never treat TCC as free global ACID.

TCC works when participants **offer reliable Try/Confirm/Cancel APIs** with stable operation IDs and idempotent handling across repeated calls. If a partner only offers "ship immediately" without hold/cancel, TCC cannot invent compensability.

## 9. Emitting Commands/Events with Local Transactions: Transactional Outbox

A common bug:

```text
BEGIN
UPDATE orders SET state = 'PAYMENT_PENDING'
COMMIT

App crashes before broker.publish(ChargePayment)
→ State saved, yet no payment command sent.
```

Reversing the order is unsafe too: emitting the payment command **before** Order DB commits lets the DB roll back after Payment Service already charged.

**Transactional outbox** persists **workflow progress and outgoing messages** inside **the same single-database transaction**:

```text
Local transaction:
  UPDATE order_workflows.state
  INSERT outbox_events(event_id, command_id, payload)
  COMMIT

Post-commit outbox relay:
  read pending events
  send to broker
  mark published / retry if needed
```

If the app crashes before commit, **both workflow progress and outbox roll back**. If commit succeeds and the relay crashes, the event remains ready to resend.

### Outbox Does Not Guarantee Exactly-Once Delivery to Brokers

If the relay sends to the broker and crashes before setting `published_at`, it can resend the same event. Therefore:

- Events carry a **stable event ID**, never regenerating IDs per resend.
- Consumers process **idempotently** and can use an **inbox/deduplication table**.
- Consumers persist business state and event-processed markers **in the same transaction** when using a local DB.
- Monitor backlogs, send attempts, DLQs, and long-failing event policies.

An Order DB + outbox transaction **is not a distributed transaction between Order DB and the broker**. It is a recoverable delivery protocol usually yielding **at-least-once** semantics, so every participant must tolerate duplicate events.

## 10. Inbox and Idempotency: Safe Retries at Every Step

Suppose `InventoryReserved` is delivered twice. If the handler blindly calls Payment Service twice, the customer may be double-charged. Distinguish:

- **Correlation ID:** `orderId` or `sagaId` tying steps of one workflow together.
- **Event ID:** identifies a specific message so consumers catch duplicate deliveries.
- **Command/operation ID:** identifies **one business intent** like `charge-payment-for-order-123`; retries reuse **the same ID**.
- **Attempt ID:** can change per attempt for logs/metrics, never replacing the operation ID.

An inbox records successfully processed event IDs:

```sql
CREATE TABLE inbox_events (
    consumer_name TEXT NOT NULL,
    event_id      UUID NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Event-handling flow:

```text
BEGIN transaction in consumer DB
  INSERT inbox(consumer, event_id) ON CONFLICT DO NOTHING
  if already exists: skip reprocessing
  if new event:
      check current state/version
      conditionally transition state
      INSERT outbox for next step if needed
COMMIT
ACK broker only after local commit
```

If processing fails before commit, the inbox must roll back with state so redelivery gets another chance. Committing the inbox **before** business changes causes retries to skip unfinished work. Also avoid marking an event "processed" when it merely **arrived out of order and needs deferred processing**.

**An event-ID inbox is insufficient if upstream mints two distinct event IDs for the same operation.** Guarding against duplicate side effects requires stable business keys like `UNIQUE(payment_operation_id)` in Payment DB or idempotency keys at the payment provider.

## 11. Designing Workflow and Outbox Tables on PostgreSQL

Minimal illustrative orchestrator schema:

```sql
CREATE TABLE order_workflows (
    order_id    UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    state       TEXT NOT NULL CHECK (state IN (
        'RESERVE_PENDING',
        'PAYMENT_PENDING',
        'SHIPMENT_PENDING',
        'COMPLETED',
        'REJECTED',
        'REFUND_PENDING',
        'RELEASE_PENDING',
        'COMPENSATED',
        'NEEDS_REVIEW'
    )),
    version     BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id      UUID PRIMARY KEY,
    order_id      UUID NOT NULL REFERENCES order_workflows(order_id),
    command_id    UUID NOT NULL UNIQUE,
    event_type    TEXT NOT NULL,
    payload       JSONB NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at  TIMESTAMPTZ
);

CREATE INDEX outbox_unpublished_idx
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

These tables store **orchestration state and unsent commands**, not the actual business tables for orders, payment ledgers, or reservations in each service. Production systems need retention/partitioning policies, auditing, tenant/access controls, and error/retry metadata.

### Atomically Initializing Workflow and First Command

```sql
BEGIN;

INSERT INTO order_workflows(order_id, request_id, state)
VALUES (:order_id, :request_id, 'RESERVE_PENDING')
ON CONFLICT (request_id) DO NOTHING
RETURNING order_id;

-- INSERT outbox ReserveInventory ONLY if the workflow INSERT returned 1 row.
INSERT INTO outbox_events(
    event_id, order_id, command_id, event_type, payload
)
VALUES (
    :event_id, :order_id, :reserve_command_id,
    'ReserveInventory', :payload::jsonb
);

COMMIT;
```

**Note:** the snippet above shows two steps with an application-enforced conditional branch; **never unconditionally run the outbox INSERT if the workflow INSERT returned 0 rows**. When `request_id` already exists, read back the outcome, compare business payloads, and respond/handle per idempotency protocol. On lost commit ACKs, reconcile at the primary before retrying.

`:name` placeholders illustrate parameter binding; plain JDBC uses `?`. Never concatenate user input directly into SQL.

### Conditional State Transitions

Upon receiving confirmation that inventory reserved stock:

```sql
BEGIN;

UPDATE order_workflows
SET state = 'PAYMENT_PENDING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND state = 'RESERVE_PENDING';
-- Must verify exactly 1 row was updated.

INSERT INTO outbox_events (
    event_id, order_id, command_id, event_type, payload
)
VALUES (
    :event_id, :order_id, :charge_command_id,
    'ChargePayment', :payload::jsonb
);

COMMIT;
```

As with initialization, execute `INSERT outbox` only when the state transition succeeds. If `UPDATE` returns 0 rows, **do not assume inventory failed**: it could be a duplicate event, a late arrival, an already-compensated workflow, or progression via another path. Inspect current state and decide whether to ignore, defer, handle conflicts, or send to DLQ.

The predicate in `UPDATE` acts as a **state guard**. `version` adds optimistic concurrency and audit support. Never allow a stale worker to push `COMPENSATED` back to `PAYMENT_PENDING` upon receiving a delayed event.

## 12. Java/Spring: Persisting Inbox, State, and Outbox in One Transaction

The example below illustrates an event handler on **the same PostgreSQL datasource and Spring transaction manager** using `JdbcTemplate`. It assumes the tables above plus `inbox_events`, invoked through a Spring-managed proxy. Java 17+ supports text blocks and `UUID.nameUUIDFromBytes(...)`.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class OrderSagaEventHandler {
    private final JdbcTemplate jdbc;

    public OrderSagaEventHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void onInventoryReserved(
            UUID eventId, UUID orderId, BigDecimal amount) {

        int claimed = jdbc.update("""
            INSERT INTO inbox_events (consumer_name, event_id)
            VALUES ('order-saga', ?)
            ON CONFLICT DO NOTHING
            """, eventId);

        if (claimed == 0) {
            return; // Event already processed in a prior commit.
        }

        int changed = jdbc.update("""
            UPDATE order_workflows
               SET state = 'PAYMENT_PENDING',
                   version = version + 1,
                   updated_at = CURRENT_TIMESTAMP
             WHERE order_id = ?
               AND state = 'RESERVE_PENDING'
            """, orderId);

        if (changed != 1) {
            // Rolls back inbox too: event not yet confirmed processed.
            // Consumer layer classifies: out-of-order,
            // stale event, or workflow already in terminal state.
            throw new IllegalStateException(
                    "Unexpected saga state for order " + orderId);
        }

        // Assumes each order has at most one charge intent.
        UUID commandId = UUID.nameUUIDFromBytes(
                ("charge:" + orderId).getBytes(StandardCharsets.UTF_8));

        jdbc.update("""
            INSERT INTO outbox_events (
                event_id, order_id, command_id, event_type, payload
            ) VALUES (
                ?, ?, ?, 'ChargePayment',
                jsonb_build_object(
                    'orderId', CAST(? AS text),
                    'commandId', CAST(? AS text),
                    'amount', CAST(? AS numeric)
                )
            )
            """,
            UUID.randomUUID(), orderId, commandId,
            orderId.toString(), commandId.toString(), amount);
    }
}
```

Here, **inbox + state transition + outbox commit or roll back together**. When the broker redelivers **the same event ID** post-commit, the handler sees the inbox entry and skips. If the process crashes pre-commit, the inbox rolls back too so redelivery is not skipped.

Production limits to address:

1. **Out-of-order/stale events:** the handler throws and rolls back the inbox; the consumer layer must classify afterward, marking irrelevant events or parking deferred ones. Never retry indefinitely against a valid terminal state.
2. **Event source trust:** authenticate source, validate payload, `orderId`, amount, tenant, and permissions before transitioning state; never trust an incoming event solely because it carries a UUID.
3. **Stable operation IDs:** deriving `commandId` from `orderId` works only when each order has **one charge attempt**. If multiple charges are valid, include an identifier for **each charge intent** so they do not falsely block one another.
4. **Never call Payment Service inside the local transaction:** the handler only writes the outbox; relays dispatch commands post-commit.
5. **Multi-worker races:** unique inbox, state guards, and transactions block certain races, yet you still need explicit rules for late events and compensation branches.
6. **Relay reliability:** outbox events must send to the broker with retries that preserve the command ID; enforce claim/lock policies and protect against concurrent relays.

This snippet clarifies **local transaction boundaries and durable messaging**. It does not implement an end-to-end saga or prove exactly-once across all services.

## 13. Uncertain Whether Commit/Charge Succeeded: Never Guess State

One of the hardest failure classes is an **indeterminate outcome**. Example:

```text
Order Saga sends ChargePayment(command_id = P)
             |
             v
Payment Service receives P
  - records payment
  - COMMITs local database
             |
       Network drops before ACK
             X
Order Saga times out, unsure if payment committed
```

**Wrong:** treat every timeout as "not charged" and send a new `command_id`. Payment Service may double-charge.

**Right:** keep `command_id = P`; Payment Service enforces uniqueness via e.g. `UNIQUE(payment_operation_id)` and exposes status lookup by `P`. On timeout, the orchestrator **reconciles against the authoritative source** or retries **with the same `P`** via an idempotent protocol.

If an external payment provider supports idempotency keys, check **their retention window and guarantee scope**; never assume keys live forever. When a provider lacks reliable lookup, move the workflow to `NEEDS_REVIEW` for human reconciliation before issuing another potentially chargeable call.

Calling `rollback()` on Order Service's JDBC connection **cannot determine and cannot undo** whether Payment Service committed.

### Retries and Compensations Must Both Be Duplicate-Safe

Duplicate protection is not just for forward steps. If a refund times out after funds were refunded:

- Keep the same `refund_operation_id` when querying or retrying.
- Never issue a second refund with a new ID just because the ACK dropped.
- Record the final outcome from the provider/Payment DB.
- Distinguish *refund initiated* from *refund settled*: providers may process asynchronously.

For releasing inventory, update conditionally by `reservation_id` and status so repeated releases **never add stock multiple times**. Never write compensations as an unconditional `UPDATE available = available + quantity` on every retry.

## 14. Timeouts, Leases, and Long-Running Steps

A saga can last minutes or days. Understand the different kinds of timeouts:

| Timeout | Meaning | Mistake to avoid |
| --- | --- | --- |
| HTTP timeout | Client stopped waiting for response | Assuming partner definitely did not act |
| Broker redelivery timeout | Consumer failed to ACK in time; may redeliver | Thinking prior work was canceled or rolled back |
| DB lock/statement timeout | Limit waiting on locks/queries in DB | Confusing with unrelated business deadlines |
| Reservation expiry | Resource hold valid until a timestamp | Confirming post-expiry without re-checking |
| Worker lease | Temporary processing ownership preventing concurrent drivers | Treating expired lease as proof the old worker stopped external calls |
| Business deadline | Moment to pivot workflow or notify users | Auto-compensating before knowing if side effects happened |

A slow worker can lose its lease and **keep running** after another worker took over. To stop stale workers from corrupting state, enforce **version checks/compare-and-set or fencing tokens** at write targets. If external calls occurred without fencing, rely on operation IDs and reconciliation to resolve duplicates.

Watch out for clocks: services can experience clock skew. For resource holds, designate one system **authoritative for hold expiration**, never letting clients infer expiration purely from their own local clocks.

## 15. Consistency: Which Invariants Hold Immediately vs. After the Workflow?

Sagas expose committed intermediate states prior to completion. Designs must distinguish two invariant classes:

### Invariants That Must Hold Immediately in Each Local Database

For instance, Inventory DB must prevent:

- Negative stock.
- Holding the same reservation ID twice.
- Releasing the same reservation twice and inflating stock.
- Confirming an expired/canceled reservation, if rules forbid it.

Use local transactions, `CHECK`, `UNIQUE`, `UPDATE ... WHERE ...`, versioning, and locking in Inventory DB. These protections do not depend on whether Order Service uses choreography or orchestration.

### Invariants Required Only Once the Workflow Finishes

Example: "A `COMPLETED` order must have confirmed final payment and created a shipment per policy." While `PAYMENT_PENDING`, lacking a shipment is valid.

**Transitions into `COMPLETED`** must be guarded: transition only upon authoritative events matching order/operation IDs and state/version. Never let a notification handler mark `COMPLETED` upon seeing `PaymentCharged` without verifying shipping finished.

### Reading Data During Intermediate States

Dashboards or APIs reading projections from events, replicas, or caches may **lag** behind committed local data. For critical decisions, pick read sources with matching freshness/consistency; never conclude an earlier step never happened simply because "a replica hasn't seen the row yet."

**Eventual consistency** requires practical bounds: which intermediate states are permitted, who drives progress, deadlines, retries, backlogs, and escalation paths. It never means workflows may hang indefinitely undetected.

## 16. When to Choose 2PC, Saga, TCC, or One Database?

| Context | Direction worth considering | Key decision questions |
| --- | --- | --- |
| Tables in one DB, short transactions | **One ACID transaction** | Do resources truly need splitting across services? |
| XA-supporting resources, atomic commit needed, ops cost accepted | **2PC/XA** with transaction coordinator | Do all participants support it? Can ops recover prepared transactions? |
| Services with separate local DBs, business-compensatable steps | **Saga** (orchestration or choreography) | Are intermediate states and compensations acceptable? |
| Resources supporting timed hold/confirm/cancel | **TCC** or matching reservation flow | How are expiration, duplicates, and confirm/cancel races handled? |
| Just need reliable event emission post-local-commit | **Transactional outbox + idempotent consumer** | Are broker relays, retries, and backlog monitoring in place? |
| Irreversible side effects (shipped goods, read messages) | **Workflow with non-compensatable points and manual review** | Can the action be deferred or an alternate recovery designed? |

**Do not rush into microservices when invariants need strong multi-table transactions.** Sometimes one database with clear application boundaries is cleaner than a complex saga. Conversely, when business units own separate data and compensations work, forcing everything into XA increases coupling and operational drag.

### Choosing Orchestration vs. Choreography?

Multi-step sagas with long timeouts and complex compensations usually benefit from an **orchestrator persisting durable state**. With a few loosely coupled events and simple error paths, **choreography** can suffice. Either way, establish **event contracts, correlation IDs, idempotency, and recovery procedures**.

## 17. Operational Observability: Knowing Where Sagas Get Stuck

Distributed systems need more than HTTP 500 dashboards—they need **business-progress visibility**:

| Metric / signal | Helps answer |
| --- | --- |
| Saga count by state and age | How many orders have stayed `PAYMENT_PENDING` too long? |
| `NEEDS_REVIEW` workflow count | How many tasks could not safely conclude automatically? |
| Active/failed compensations | Are compensations stuck needing manual intervention? |
| Outbox backlog and oldest event age | Are committed commands sitting unsent? |
| Inbox duplicate / unique conflicts | Is the broker redelivering heavily? Are command IDs misused? |
| Event-to-local-state latency | How long does each workflow step take? |
| Timeout, retry, and DLQ rates | Which dependency is failing, and is backoff preventing storms? |
| Replication lag / failover events | Are read sources fresh enough for reconciliation? |
| Payment/refund status by operation ID | Did actions succeed without the caller receiving updates? |

Logs/traces should include `orderId`, `sagaId`, `commandId`, `eventId`, step name, and state transition. Never log card numbers or payment secrets. For each command, retain enough evidence to distinguish **command emitted**, **ACK received**, **business outcome confirmed**, and **workflow updated**.

Establish clear policies:

1. Retry within a bounded window with backoff + jitter and the same operation ID.
2. Reconcile from authoritative sources on unknown outcomes.
3. Cap workers/connections so struggling participants are not flooded.
4. Route malformed or chronically failing tasks to DLQ/parking queues.
5. Maintain runbooks so operators act on real state rather than "refunding again just to be sure."

## 18. Testing Failures at Every Boundary Transition

Never judge a saga by happy paths alone. Tests must simulate **post-commit crashes**, **lost ACKs**, **duplicate deliveries**, and **concurrent worker races**.

| Scenario | What must be proven |
| --- | --- |
| Order DB commits with outbox, worker dies pre-publish | Event stays in outbox and publishes on recovery |
| Broker gets event, relay dies before marking sent | Duplicate publish may occur, yet consumer applies effect only once |
| Consumer inserts inbox, fails before updating state | Whole transaction rolls back; event can be retried |
| Two consumers receive the same event ID | Only one business update commits; the other detects duplicate |
| Two distinct event IDs carry same operation ID | Participant blocks duplicate side effect via operation ID |
| Payment commits, ACK drops | Orchestrator reconciles by ID without creating a new charge |
| Refund commits, ACK drops | Never refunds twice; keeps reconciling refund status |
| Inventory hold expires while Payment runs | Workflow re-checks hold state before confirming, with valid compensation |
| `PaymentCharged` arrives after `COMPENSATED` | Late event never reverts workflow back to charging; triggers external audit |
| Old worker resumes after lease expiry | Version/fencing prevents stale worker from overwriting newer state |
| Failover to lagging replica | Never concludes no payment solely from replica reads; flags guarantee gaps |
| Non-compensatable step fails | Enters `NEEDS_REVIEW` with actionable intervention path |

### Concrete Testing Exercise

Suppose `orderId=O` and Payment Service enforces unique `payment_operation_id=P`. Send `ChargePayment(P)` **twice concurrently**, dropping one client's ACK. Expected results:

1. Payment DB records **at most one charge effect** for P within designed guarantees.
2. Retries reuse P and read back the same committed outcome.
3. Order Saga leaves `PAYMENT_PENDING` **only with valid evidence**.
4. If Shipping rejects, refunds use a **separate stable refund operation ID**, never reusing P for a different intent.
5. If refund outcome is unknown, the workflow does not declare `COMPENSATED` without completion proof.
6. Every terminal state carries an audit trail immune to overwrites from stale workers.

Run tests against **real databases and brokers in controlled test environments** with active disconnects, worker kills, and event scheduling. Mocked unit tests validate orchestration branches, yet never verify unique constraints, transaction isolation, outbox recovery, or real delivery schedules.

## 19. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "Putting `@Transactional` on Order Service rolls back Payment Service." | Only resources sharing that transaction manager/protocol sit inside its commit boundary. |
| "A saga is like a global transaction with undo steps." | Saga steps committed separately; compensation is a new business action that can fail. |
| "2PC is always the best way to keep data consistent." | Needs supporting participants, blocking/recovery handling, and coordination cost; excludes physical actions. |
| "HTTP timeout means the partner never processed it." | The partner may have committed before the ACK dropped. |
| "Having an outbox means the broker delivers events exactly once." | Relays can resend; consumers need inboxes/idempotency and stable IDs. |
| "A single unique `event_id` prevents double charges." | Two events with different IDs can represent one payment intent; enforce business keys too. |
| "Lease expiration means the old worker stopped." | The old worker may keep running; enforce fencing/versions or idempotency. |
| "Using sagas removes the need for ACID inside services." | Each step must still guard local invariants with transactions and constraints. |
| "If compensation fails, just report the workflow rolled back." | Keep intermediate/`NEEDS_REVIEW` state and continue recovering. |
| "Eventual consistency means things fix themselves without monitoring." | Requires deadlines, retries, reconciliation, metrics, DLQs, and operational ownership. |
| "A `PaymentCharged` event suffices to mark an order `COMPLETED`." | Verify all workflow requirements, such as shipping reaching its required state. |

## 20. Self-Check Questions

**Question 1.** Order DB commits, then Payment Service times out. Does calling `rollback()` on Order Service's connection undo the charge?

**No.** Payment is a separate resource and may have committed. Reconcile by payment operation ID, then proceed or compensate based on real state.

**Question 2.** Why should you not publish to the broker before committing Order DB?

Because consumers can process the command while Order DB rolls back, leaving external side effects with no matching committed order/state. Putting an outbox in the local transaction closes this gap.

**Question 3.** Can an outbox relay send a message twice?

**Yes.** If the broker received it yet the relay crashed before marking published, it will resend. Consumers must deduplicate/be idempotent and ACK only after their local transaction completes properly.

**Question 4.** Is refunding a captured charge an ACID rollback?

**No.** A refund is a new business transaction that can incur fees or asynchronous settlement. The original charge history must remain for auditing.

**Question 5.** Does `UNIQUE(event_id)` in an inbox guarantee against double-charging?

**Not by itself.** One charge intent might arrive in two messages with different event IDs. Payment Service also needs `UNIQUE(payment_operation_id)` or a business-intent idempotency key.

**Question 6.** Why does a saga still need transaction isolation and conditional updates inside Inventory DB?

Because two sagas can concurrently claim the same stock. Inventory bounds must be enforced at write time via transactions, locks, or `UPDATE ... WHERE ...`; workflows do not make races disappear.

**Question 7.** For multi-day processes with irreversible steps, should choosing 2PC vs. saga be based on orchestration code length?

**No.** Evaluate participant contracts, timeouts, compensability, intermediate states, availability, and recovery. Long processes with physical steps require workflows and escalation policies rather than stretching one database transaction.

**Question 8.** When `PaymentCharged` arrives late after an order is `COMPENSATED`, should the orchestrator automatically reset it to `PAYMENT_PENDING`?

**No.** Investigate the cause, operation ID, and actual state in Payment Service; an additional refund or reconciliation may be needed. State guards block stale workers or late events from blindly reversing terminal states.

## Conclusion

**Distributed transactions, compensation, and business workflows solve different problems.** 2PC/XA coordinates commits across protocol-supporting resources; sagas orchestrate local transactions that may need business compensation; TCC uses timed hold–confirm–cancel when domains permit. None eliminates timeouts, ambiguous outcomes, duplicate events, or irreversible side effects.

When building Java persistence foundations, start from **business invariants and authoritative data boundaries**, enforce strong local transactions inside each service, persist durable workflow state, emit commands via outboxes, receive via inboxes/idempotency, and build reconciliation for both forward and compensating paths. A workflow is trustworthy when it can **explain, recover, and test outcomes after failures**—not just run smoothly on the happy path.
