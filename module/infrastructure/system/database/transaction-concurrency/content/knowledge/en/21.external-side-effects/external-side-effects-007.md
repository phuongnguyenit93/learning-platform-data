# When Do You Need Distributed Transactions or Compensating Actions?

A local database transaction can guarantee that multiple changes commit or roll back together when they fall within the scope of one transaction manager and supported participating resources. However, a real-world business workflow often crosses multiple systems: creating an order in a database, reserving stock in an inventory service, charging via a payment gateway, publishing an event to a message broker, and requesting a carrier to pick up the parcel.

No standard JDBC transaction automatically covers all of those steps. If the database commits while the payment call fails, or payment succeeds while the application loses connectivity before recording the outcome, the system can end up in a partially completed state.

There are two main design directions:

- **Distributed transactions:** coordinating multiple resource managers so resources commit or roll back together under a protocol such as Two-Phase Commit (2PC), often via XA/JTA.
- **Workflows of multiple local transactions with compensating actions** (*Saga/compensation*): each service commits its own data; if a subsequent step fails, the system executes reverse business actions to bring the workflow to an acceptable state.

Distributed transactions fit when strong atomicity is required across resources that support a shared protocol and the coordination overhead is acceptable. Sagas fit when a workflow spans independent services, intermediate states are acceptable, and business compensations exist for completed steps. A compensating action is not a database rollback: it is a new, business-meaningful action committed separately.

## 1. When Is a Local Transaction Sufficient?

If all changes occur inside a single database transaction managed by the same transaction manager, a distributed transaction is usually unnecessary.

For example, creating an order and its line items in the same database:

```sql
BEGIN;

INSERT INTO orders (id, customer_id, status)
VALUES (9001, 42, 'PENDING');

INSERT INTO order_item (order_id, product_id, quantity)
VALUES
    (9001, 100, 2),
    (9001, 200, 1);

COMMIT;
```

If a statement fails before commit, the application can roll back and neither the order nor its line items are confirmed. Multiple tables in the same database do not automatically mean a distributed transaction.

A local transaction can also span multiple tables or schemas if they belong to the same resource and transaction manager. Conversely, two database connections managed by two independent resource managers may require a coordination mechanism if the business demands an atomic commit across them.

Scenarios that typically go beyond a local transaction:

- One service writes to its own database, and another service writes to a different database.
- An application needs to coordinate a database and a message broker as two resources that must commit atomically.
- A workflow must update multiple independent resource managers, such as two databases or a database and a JMS provider.
- An operation calls an external service creating effects that cannot be rolled back by a local transaction, such as capturing funds, booking seats, or issuing a shipping label.

What must be determined is not merely "how many databases exist," but **which changes must be confirmed together as one unit** and whether those resources can participate in the same transaction protocol.

## 2. Distributed Transactions and Two-Phase Commit

Two-Phase Commit (2PC) is a coordination protocol enabling multiple participants to collectively decide to commit or roll back a distributed transaction. A coordinator manages the process; participants are resource managers capable of preparing and completing transactions under the protocol.

2PC has two phases:

1. **Prepare phase:** the coordinator asks every participant to prepare to commit. Each participant checks whether it can complete, writes the required state to durable logs, and replies `PREPARED` or `ABORT`.
2. **Commit phase:** if all participants reply `PREPARED`, the coordinator decides to commit and notifies the participants. If any participant cannot prepare, the coordinator decides to abort/roll back per the protocol.

```text
                 Coordinator
                      |
          PREPARE ----+------------------+
             |                           |
             v                           v
        Database A                  Database B
        prepare, hold               prepare, hold
        state                       state
             |                           |
       PREPARED                      PREPARED
             +-------------+-------------+
                           |
                    COMMIT decision
                           |
              +------------+------------+
              v                         v
          COMMIT A                  COMMIT B
```

If a participant replies that it cannot prepare, the coordinator broadcasts an abort decision. If the coordinator or network fails after participants have prepared but before receiving the final decision, participants can enter an *in-doubt* state and must retain necessary locks/resources until the decision is recovered.

2PC provides atomic commit coordination among participants supporting the protocol. It does not mean any arbitrary HTTP service can participate. A payment REST API or external vendor typically does not join XA/JTA simply because the application invokes the API inside a `@Transactional` method.

## 3. XA/JTA in Java Applications

In enterprise Java, XA and Jakarta Transactions/JTA can coordinate multiple XA-capable resource managers. The transaction manager acts as the coordinator; XA resources participate in prepare/commit.

Examples of resources that can be coordinated:

- An XA data source for a database.
- An XA connection factory for a JMS provider.
- A transaction manager supporting resource enlistment and commit coordination.

The snippet below illustrates only the declarative boundary, not a complete XA configuration:

```java
@Transactional
public void createOrderAndPublishMessage(Order order) {
    orderRepository.save(order);
    jmsTemplate.convertAndSend("order.created", order.getId());
}
```

This snippet can be coordinated under XA only if both the database and JMS resource are configured for XA, enlisted in the same JTA transaction, and the transaction manager supports the proper protocol. If `jmsTemplate` uses a non-XA connection factory or the transaction manager does not manage that resource, the two operations are not automatically atomic with each other.

### Benefits and Costs of 2PC

| Aspect | Characteristics |
|---|---|
| Atomicity | Protocol-compliant participants follow the same commit/abort decision |
| Prerequisites | Every coordinated resource must support and be properly enlisted |
| Locks and resources | Participants may hold locks/resources after prepare until the final decision |
| Latency | Adds network round-trips and durable log writes |
| Recoverability | Requires coordinator logs and procedures for resolving in-doubt transactions |
| Scalability | Can pressure resource managers when transactions are numerous or long-lived |
| External services | Standard HTTP APIs do not automatically participate in XA |

2PC generally fits short workflows across reliable XA-capable resource managers with strict atomic commit requirements. It is poorly suited for workflows spanning minutes or hours, or crossing services without XA support.

## 4. In-Doubt Transactions and Coordinator Recovery

After the prepare phase, a participant may have persisted the `PREPARED` state and held associated resources. If the coordinator stops before sending the final decision, the participant cannot unilaterally commit or roll back because doing so could leave other participants inconsistent.

```text
Coordinator sends PREPARE
Database A -> PREPARED
Database B -> PREPARED
Coordinator logs COMMIT decision
Coordinator stops before notifying B

Database A may receive COMMIT.
Database B remains in-doubt until it obtains the decision.
```

Upon restart, the transaction manager uses its durable log to recover the decision and resume notifying participants. Operators must know how to inspect and resolve in-doubt transactions for their specific database and transaction manager. Never arbitrarily clear prepared state or manually roll back a participant without determining the coordinator's decision.

A stalled XA transaction can hold locks and block other transactions. Therefore, if using XA, monitor transaction duration, prepared/in-doubt counts, coordinator health, and recovery capability of each resource manager.

## 5. Why Do Many Systems Choose Sagas?

In a microservices architecture, each service usually owns its own database. An order may pass through order, inventory, payment, and shipping services. These services typically do not share connections or a transaction manager and do not participate in a single XA transaction.

Instead of keeping a distributed transaction open across network calls, a Saga splits the workflow into multiple **local transactions**. Each step commits independently and emits a result/event for the next step to execute.

Example order placement workflow:

1. Order Service creates the order in `PENDING` state.
2. Inventory Service reserves stock and commits the reservation.
3. Payment Service captures or authorizes payment and commits payment state.
4. Shipping Service creates a shipment request.
5. Order Service transitions the order to `CONFIRMED`.

If payment fails after inventory reserved stock, the system must invoke a compensating action to release the reservation. If creating the shipment fails after payment capture, the business may require a refund and stock release.

```text
T1: Create PENDING order
       |
       v
T2: Reserve stock (Inventory)
       |
       v
T3: Charge payment (Payment)
       |
       v
T4: Create shipment (Shipping)
       |
       v
T5: Order CONFIRMED

If T3 fails:
  C2: Cancel reservation, return stock to inventory
  C1: Order transitions to CANCELLED/FAILED
```

A Saga does not hold all database transactions open at once. Each service commits its local transaction before proceeding to the next step. On failure, the system executes compensating actions for already-committed steps and may need to retry compensations if a service is temporarily unavailable.

## 6. What Is a Compensating Action?

A *compensating action* is a new business operation intended to reverse or mitigate the impact of an earlier completed step.

Examples:

| Completed step | Possible compensating action |
|---|---|
| Reserve 2 items in inventory | Cancel reservation and restore available quantity |
| Charge customer | Create a refund request |
| Create shipment | Cancel shipment if carrier still permits |
| Award loyalty points | Record a debit adjustment transaction |
| Book reservation | Cancel booking and release seat/slot |
| Send notification | Send a correction notice if business permits |

Compensation is not a historical rollback. For example, if 1,000,000 VND was charged and then 1,000,000 VND was refunded, the system still retains two events: the charge and the refund. The net balance may return to the original amount, yet the audit trail still reflects what happened.

Some side effects cannot be fully reversed:

- Sent emails or notifications cannot be pulled out of the recipient's inbox.
- Delivered goods may require a return workflow; delivery cannot be made as if it never happened.
- A captured payment may require a refund with its own processing time and fees.
- Data already read or acted upon externally cannot be "forgotten" by a rollback.

Hence, compensation often introduces new business states—such as `REFUND_PENDING`, `CANCEL_REQUESTED`, or `RETURN_IN_PROGRESS`—rather than restoring the byte-for-byte initial state.

## 7. Saga Orchestration and Choreography

There are two common organizational styles.

### Orchestration: A Central Coordinator

A Saga orchestrator tracks which step the workflow is in, invokes the next service, and decides on compensating actions when errors occur.

```text
             Order Saga Orchestrator
               /        |        \
              v         v         v
         Inventory   Payment   Shipping
           reserve    charge     create
              |         |          |
              +---------+----------+
                        |
                   track state
```

Advantages:

- Business flow and step ordering are visible in one place.
- Conditions, timeouts, retries, and compensations are easy to express.
- Saga state can be queried to see which step is currently stopped or active.

Costs:

- The orchestrator becomes a component that must be operated and scaled.
- Avoid pulling too much child-service domain logic into the orchestrator.
- Commands sent to services and Saga state must be durably persisted.

### Choreography: Services React to Events

There is no single coordinator directly calling each step. Each service emits events after its local transaction; other services consume events and perform the next step.

```text
OrderCreated
     |
     v
Inventory Service -> InventoryReserved
                            |
                            v
                    Payment Service
                            |
                  PaymentSucceeded
                            |
                            v
                    Shipping Service
```

If payment fails, Payment Service emits `PaymentFailed`; Inventory Service receives the event and cancels the reservation; Order Service updates the order status.

Advantages:

- Services have less direct dependency on a central coordination API.
- Scales by events and separates responsibilities by domain.
- Easy to add new consumers when event contracts are stable.

Costs:

- Workflow logic is spread across many consumers and topics, hard to trace without correlation IDs.
- Dependencies and event cycles can become hard to understand.
- Must handle duplicate messages, late arrivals, and out-of-order delivery.
- Hard to tell the overall Saga state without an aggregating view.

| Criterion | Orchestration | Choreography |
|---|---|---|
| Coordination | One coordinating component | Services react to events |
| Workflow tracking | More centralized state | Requires correlation and event aggregation |
| Coupling | Orchestrator calls services | Services depend on event contracts |
| Best fit | Workflows with branching, conditions, and clear compensations | Simple event flows with loosely coupled domains |
| Risk | Orchestrator becomes a critical single point to manage | Event flows hard to trace and prone to implicit coupling |

## 8. Order Placement Saga Example with Compensation

Suppose a workflow has four local transactions:

- `T1`: create `PENDING` order.
- `T2`: Inventory reserves stock.
- `T3`: Payment captures funds.
- `T4`: Shipping creates shipment and Order transitions to `CONFIRMED`.

Compensating actions:

- `C2`: cancel Inventory reservation.
- `C3`: refund via Payment.
- `C4`: cancel shipment if created and still allowed.

If `T3` fails after `T2` succeeded:

```text
T1 CreateOrder(PENDING)       COMMIT
        |
        v
T2 ReserveInventory           COMMIT
        |
        v
T3 ChargePayment              FAIL
        |
        v
C2 ReleaseInventory          COMMIT
        |
        v
T1 UpdateOrder(CANCELLED)    COMMIT
```

Each step has its own transaction. If `C2` fails because Inventory Service is temporarily down, the Saga must not forget the required compensation. It must persist `COMPENSATION_PENDING`, perform bounded retries, or route to an error queue to resume later.

Example overall states:

| Saga status | Meaning |
|---|---|
| `STARTED` | Request received and workflow created |
| `RESERVING_INVENTORY` | Reserving stock |
| `CHARGING_PAYMENT` | Processing payment |
| `CREATING_SHIPMENT` | Creating shipment |
| `COMPLETED` | Required steps finished |
| `COMPENSATING` | Running compensating actions |
| `COMPENSATION_PENDING` | A compensation step is incomplete and needs retry |
| `COMPENSATED` | Required compensating steps finished |
| `MANUAL_REVIEW` | Operator intervention required |

Not every Saga needs these exact states. What matters is clearly modeling the in-progress step, committed steps, steps needing compensation, and final outcomes.

## 9. Compensation Must Be Idempotent

A compensating action can also be sent multiple times. For example, an orchestrator sends a refund command, Payment Service executes it successfully, and the response is lost. The orchestrator does not know whether the refund ran and resends the command. If every call creates a new refund, the customer could be refunded twice.

Therefore, each step and each compensation should carry a stable business identifier:

- `saga_id`: identifies the entire workflow.
- `step_id`: identifies the specific step.
- `compensation_id`: identifies the compensating action.
- `idempotency_key`: deduplication key for the same business effect.
- `correlation_id`: links logs, traces, and messages across the workflow.

Example:

```text
Saga: order-9001
Payment operation: charge-order-9001
Compensation: refund-order-9001

First refund call -> Payment creates refund, response lost
Second refund call -> same idempotency key
Payment recognizes existing refund and returns the prior result
```

The idempotency record must be written atomically alongside the business effect in the service owning that effect. Do not merely save an idempotency key in the orchestrator and assume the target service will automatically deduplicate.

## 10. Transactional Outbox: Solving Dual-Write Between Database and Message Broker

A service often needs to update its database and publish a message. If executed as two separate actions:

```text
UPDATE orders SET status = 'CONFIRMED';
COMMIT;
PUBLISH OrderConfirmed;
```

There are two failure windows:

- Database commits successfully, then the process dies before publishing: the message is lost.
- Publishing succeeds, then the database rolls back: consumers receive an event for a change that never committed.

A transactional outbox closes this gap by writing business changes and the outbox event inside the same local transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = 9001;

INSERT INTO outbox_event (
    event_id, aggregate_type, aggregate_id, event_type, payload, created_at
)
VALUES (
    'evt-9001-confirmed', 'Order', '9001',
    'OrderConfirmed', '{"orderId":9001}', CURRENT_TIMESTAMP
);

COMMIT;
```

After commit, a relay/worker reads the outbox and publishes the message to the broker. If the relay dies after publishing but before marking the event as sent, it may publish again. Thus, an outbox typically guarantees *at-least-once* delivery; consumers must deduplicate or process idempotently.

An outbox does not turn the database and broker into an XA transaction. It guarantees that the database change and **the intent to emit an event** are stored atomically in the same database transaction. Delivery to the broker happens afterward and may repeat.

## 11. Consumer Inbox/Deduplication

A consumer can receive the same message multiple times due to broker redelivery, relay retries, or lost acknowledgments. An inbox table tracks processed events.

```sql
CREATE TABLE inbox_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

The consumer processes the event and writes the inbox record in the same transaction as the business changes:

```sql
BEGIN;

INSERT INTO inbox_event (consumer_name, event_id, received_at)
VALUES ('inventory-service', 'evt-9001-confirmed', CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING;

-- Application checks inserted row count.
-- If the event already existed, skip business processing.
-- If new, update inventory in the same transaction.

COMMIT;
```

`ON CONFLICT DO NOTHING` is PostgreSQL syntax; other databases have equivalent syntax. What matters is that the deduplication record and business changes commit together. If the inbox is written first and the business transaction rolls back, subsequent redeliveries might be skipped even though the work was never performed.

## 12. Compensation Is Not Always an Exact Mathematical Inverse

A compensating action must reflect business semantics, not just invert data arithmetic.

For instance, a reservation held 2 items. Meanwhile, price or stock may have changed. Cancelling the reservation should release the exact reserved quantity tied to the reservation ID, not blindly add 2 to a current column while ignoring reservation state.

For payments:

- If only authorized, you can void the authorization.
- If already captured, a refund is usually needed.
- Refunds can take time, incur fees, or fail; their state must be tracked separately.

For shipping:

- If the parcel has not been picked up, it can be cancelled.
- If already handed over to the carrier, a return or intercept flow is needed instead of assuming instant cancellation.

Therefore, compensation must inspect the current state of the original effect and may have multiple outcomes such as `COMPENSATED`, `COMPENSATION_PENDING`, `COMPENSATION_FAILED`, or `MANUAL_REVIEW`.

## 13. Compensation Ordering and Step Dependencies

If a Saga has multiple committed steps, compensations generally run in reverse order of dependent steps. However, you cannot always reverse the sequence mechanically; base it on business dependencies.

Example:

```text
T1: Reserve inventory
T2: Charge payment
T3: Create shipment

If T3 fails:
  C2: Refund/void payment
  C1: Release inventory
```

If a shipment was partially created, requesting shipment cancellation may be required before refunding and releasing stock. One compensation can depend on the outcome of another compensation.

The orchestrator must persist compensation progress after each step. On process restart, it must know which steps have already been compensated and which remain pending so it can resume without repeating unintended effects.

## 14. Failures During Compensation

A compensating action is itself a call that can time out, deadlock, or lose connectivity. Thus, compensation requires:

- Retries with backoff and attempt limits.
- A stable idempotency key for the same compensation.
- Explicit states distinguishing not yet run, running, succeeded, and failed.
- Appropriate timeouts and deadlines.
- A correlation ID tracing back to the original step.
- An error queue or manual review process when automatic recovery cannot proceed.
- Alerts when compensation stays pending too long.

Do not mark a Saga `COMPENSATED` merely because the compensation command was sent. There must be evidence that the compensating step completed or reached a business-accepted state.

## 15. Comparing Distributed Transactions and Sagas

| Criterion | Distributed transaction / 2PC | Saga with compensation |
|---|---|---|
| Model | Multiple participants in one distributed commit | Sequence of independent local transactions |
| Atomicity | Atomic commit if all participants obey the protocol | No instant global rollback; uses compensation for business recovery |
| Intermediate state | Usually hidden until final commit; participants may remain prepared | Intermediate states are committed and observable |
| Locks/resources | Can hold resources during prepare | Each local transaction is short; no cross-workflow locks held |
| Infrastructure requirements | XA/JTA or compatible distributed commit protocol | Messages/events, state machine/orchestrator or choreography |
| External HTTP services | Usually cannot participate directly | Integrates via APIs with compensation/idempotency |
| Recovery | Coordinator logs, participant recovery, in-doubt transactions | Step/compensation retries, event replay, reconciliation |
| Best fit | Strong atomic commit across supporting resources | Long workflows, microservices, eventual consistency acceptable |
| Primary complexity | XA configuration, operating coordinator and prepared transactions | Designing state machines, compensation, and idempotency |

Neither option is free. 2PC adds coordination at the transaction manager layer; Sagas move complexity into business logic, workflow state, and recovery.

## 16. Choosing a Solution Based on Business Requirements

Start with these questions:

1. **Can the changes reside inside a single local transaction?** If yes, use a local transaction.
2. **Do the resource managers support XA/JTA and can they enlist under the same coordinator?** If not, 2PC is not a practical choice.
3. **Does the business require all resources to commit atomically at the exact same instant?** If yes and the infrastructure supports it, consider a distributed transaction.
4. **Are intermediate states like `PENDING`, `RESERVED`, or `PAYMENT_PENDING` acceptable?** If yes, a Saga is usually suitable.
5. **Does every committed step have a business compensating action?** If an effect is irreversible, reorder steps or accept a state requiring manual intervention.
6. **Is compensation idempotent and retryable?** If not, design deduplication and reconciliation before automating.
7. **How do you know when the workflow is finished?** You need a state machine, event correlation, and monitoring for pending steps.

| Scenario | Appropriate direction to consider |
|---|---|
| Multiple tables in the same database | Local transaction |
| Database and JMS broker both support XA, atomic commit needed | JTA/XA 2PC |
| Multiple microservices each owning a database | Saga, outbox/inbox, and idempotency |
| Calling a payment gateway or carrier over HTTP | Workflow/Saga with state and compensation |
| Irreversible effect already occurred | Reserve/authorize first, commit irreversible effect in a controlled final step, or manual review |
| Simply emitting notifications after database commit | Transactional outbox if events must not be lost |

## 17. Common Design Mistakes

- **Calling external APIs inside a long database transaction:** holds connections/locks during network waits and cannot roll back effects already applied externally.
- **Assuming `@Transactional` spans REST calls:** the annotation only manages resources supported by the transaction manager; HTTP services do not automatically join the transaction.
- **Writing to the database and publishing a message separately:** creates a dual-write window that can drop or emit false events.
- **Retrying without idempotency:** can charge money, create bookings, or send notifications multiple times.
- **Treating compensation as rollback:** compensation is a new business action that can fail or fail to restore exact original state.
- **Not persisting Saga state:** on process restart, the system does not know which steps committed or were compensated.
- **Marking complete upon merely sending a compensation request:** successful dispatch does not mean the target service finished compensating.
- **Not handling duplicate or out-of-order messages:** consumers can apply the same event repeatedly or apply stale events over newer state.
- **No manual recovery path:** some side effects cannot be compensated automatically and require operator resolution.

## 18. Observing and Operating Distributed Workflows

A Saga must be observed as a long-running operation, not just scattered logs across services. Persist:

- `saga_id` and a stable business operation ID.
- Current state, current step, and workflow definition version.
- Completed steps, active steps, and pending compensations.
- `event_id`, `correlation_id`, `trace_id`, and idempotency keys.
- Start/end timestamps of each step, retry counts, and failure causes.
- Overall deadline, per-service wait times, and scheduled compensation times.
- Final outcome: `COMPLETED`, `COMPENSATED`, `MANUAL_REVIEW`, or equivalent state.

Useful metrics include active Sagas, overdue Sagas, pending compensations, Saga completion rate, compensation failure rate, p95/p99 completion duration, and operations requiring manual review. Avoid using `saga_id` as a high-cardinality metric label; keep it in logs and traces.

Provide operational views or tooling to look up a Saga by business ID, inspect step history, safely retry compensations, and record manual interventions. Every manual action must be audited with who performed it, when, and why.

## 19. Steps to Design a Workflow with Compensation

1. **Map business steps:** identify which service owns the data and local transaction for each step.
2. **Identify commit points:** know exactly when each step produces an effect that can no longer be rolled back by an earlier transaction.
3. **Define intermediate states:** e.g., `PENDING`, `RESERVED`, `AUTHORIZED`, `CONFIRMED`.
4. **Define compensations:** each step needs a compensating action, preconditions, and possible outcomes.
5. **Design idempotency:** resending the same step or compensation must not repeat side effects.
6. **Persist state durably:** update Saga state and record outbound commands/events via an outbox in the local transaction.
7. **Handle duplicates and ordering:** use inbox/deduplication, versions, or sequences for events.
8. **Design retries and deadlines:** classify transient vs. permanent errors, backoff, attempt limits, and timeouts.
9. **Design recovery:** handle process restarts, lost messages, pending compensations, and unknown outcomes.
10. **Prepare manual review:** identify cases that cannot compensate automatically and provide audited operational procedures.

## 20. Key Takeaways

- A local transaction suffices when changes belong to the same transaction manager and jointly managed resources; multiple tables in one database do not automatically require distributed transactions.
- Distributed transactions/2PC coordinate commits across protocol-supporting participants, typically via XA/JTA.
- 2PC incurs round-trip latency, durable logging, locks/resources held during prepare, and in-doubt transaction handling.
- A standard HTTP call does not automatically join XA simply by being called from a `@Transactional` method.
- Sagas split workflows into local transactions; each step commits independently and intermediate states are observable.
- Compensation is a new business action, not a historical rollback; it can fail and needs retries.
- Compensation requires idempotency, durable state, and recovery procedures.
- A transactional outbox stores business changes and event emission intent in the same local transaction; relays can deliver duplicates so consumers must deduplicate.
- A consumer's inbox record and business changes must commit in the same transaction.
- Choose orchestration or choreography based on workflow complexity and observability needs.
- Irreversible effects require reservations/authorizations, pending states, or manual review rather than assuming full compensation is possible.

Use local transactions whenever all changes can stay within one resource manager. Choose distributed transactions only when atomic commit is truly necessary and infrastructure supports the proper protocol. For workflows spanning multiple independent services, design Sagas with outbox/inbox, idempotency, and compensating actions so the system can recover from failures while keeping a clear business audit trail.
