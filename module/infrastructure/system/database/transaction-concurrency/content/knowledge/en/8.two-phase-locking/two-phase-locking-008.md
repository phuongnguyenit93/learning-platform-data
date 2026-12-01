# Limitations of 2PL When Transactions Include Operations Outside the Database

Two-Phase Locking (2PL) helps a database coordinate concurrent transactions by governing when locks are acquired and released. This mechanism can guarantee conflict-serializable execution schedules when all relevant operations fall within the scope managed by the database.

In real-world applications, a transaction sometimes also calls an HTTP API, sends an email, publishes a message, writes a file, or invokes a payment service. Those operations lie outside the scope of the database's lock management and rollback mechanism. Therefore, 2PL cannot by itself guarantee that the entire business workflow is atomic.

The problem becomes most evident when an application performs external I/O while a database transaction remains open: locks may be held for a long time while waiting on the network; the external service may have already executed an action even though the database transaction later rolls back; or the database may commit while the external service call fails. Proper design requires defining transaction boundaries and combining patterns such as Transactional Outbox, idempotency, and Saga.

## 1. What Does 2PL Guarantee?

Under the 2PL rule, a transaction's lock lifecycle has two phases:

1. **Growing phase:** the transaction may acquire additional locks, but has not released any locks yet.
2. **Shrinking phase:** the transaction begins releasing locks and must not acquire any new locks.

Once it has released its first lock, the transaction cannot go back to acquire another lock. This rule constrains the ordering of lock acquisitions and releases so that schedules of conflicting operations can be serialized.

~~~text
Time ---------------------------------------------------------->

Growing phase                 Shrinking phase
acquire locks                 release locks
   |                              |
   v                              v
   L1 ---- L2 ---- L3 ----------- U1 ---- U2 ---- COMMIT
   |<-- can acquire more ->|      |<-- release only -->|

   After U1, the transaction must not acquire more locks.
~~~

In practice, distinguish general 2PL from **Strict 2PL**:

- 2PL defines the boundary between the lock-acquisition phase and the lock-release phase.
- Strict 2PL retains exclusive locks until the transaction commits or rolls back. This prevents other transactions from reading or writing uncommitted data in the corresponding scenarios.
- Some DBMSs also retain shared locks until the end of the transaction or use stricter variants. Details depend on the engine and isolation level.

2PL coordinates operations on resources managed by the database's lock manager. It does not manage the state of email servers, payment gateways, shipping services, message brokers, or filesystems. Nor can a database roll back an action already performed by an external system merely by issuing a `ROLLBACK` statement.

This is a critical boundary: **2PL can govern data-access schedules inside the database, but it does not automatically extend into a distributed transaction spanning every external system the application calls.**

## 2. First Limitation: Locks Held While Waiting on External I/O

Suppose an application creates an order, updates inventory, and then calls a payment service directly inside a single transaction:

~~~text
BEGIN DATABASE TRANSACTION
    |
    +-- Read order and inventory
    |
    +-- Acquire locks on rows to update
    |
    +-- Call Payment API
    |       |
    |       +-- Network wait, processing, retries, or timeout
    |
    +-- Write payment result to database
    |
COMMIT
~~~

While the application waits for the Payment API, the database transaction remains open. Depending on how the engine manages locks, locks that must be retained until commit or rollback remain held. Another transaction wanting to update the same inventory or order rows may have to wait.

Lock hold time then no longer depends solely on database query speed. It also includes network latency, provider processing time, retries, and timeout waiting.

For example, an update statement might take only a few milliseconds, while the external service takes three seconds to respond. If the application keeps the transaction open for the entire three seconds, locks may persist far longer than actually required to update the data.

### System-Wide Consequences

| Consequence | Why It Happens |
|---|---|
| Increased lock waits | Other transactions need resources still held while waiting on the external service |
| Reduced throughput | Fewer transactions can concurrently pass through contended data regions |
| Higher deadlock risk | Transactions hold locks longer, giving wait chains more time to form |
| More transaction timeouts | Service call duration adds to transaction duration and may exceed limits |
| Long-held connections | Database connections and transaction resources remain occupied while no queries are executing |
| Unpredictable load | Latency fluctuations in external systems propagate directly into database resource hold times |

A slow or unreachable external service can put heavy pressure on the database even when SQL queries themselves are fast. When many concurrent requests wait on the same provider, open transactions and held connections can spike sharply.

Not every transaction holds every lock for that entire time; lock scope and release timing depend on lock type, engine, and isolation level. However, under Strict 2PL, exclusive locks are held until the transaction ends. If the transaction is waiting on external I/O, those exclusive locks remain held.

## 3. Second Limitation: Database Rollback Cannot Undo External Actions

Suppose an application places an order and processes payment. It calls the payment gateway successfully, then writes the result to the database, but encounters an error before committing.

~~~text
Application              Database                Payment Provider
   |                         |                           |
   |--- BEGIN -------------->|                           |
   |--- UPDATE order ------->|                           |
   |                         |                           |
   |--- Charge payment --------------------------------->|
   |                         |<------ Payment success ---|
   |                         |                           |
   |--- UPDATE payment ----->|                           |
   |                         X error before COMMIT       |
   |--- ROLLBACK ----------->|                           |
   |                         |                           |
   |  Database rolled back; provider has still charged   |
~~~

After the rollback:

- The database does not record a successful payment.
- The payment provider still holds an accepted charge transaction.
- The user may have been charged even though the order in the database reverted to an unpaid state.

This does not violate 2PL rules. The lock manager did its job within the database's scope. The issue is that the payment action took place in a system not participating in the database transaction.

The same limitation applies to other external actions:

- An email already sent cannot be recalled by a rollback.
- A message already processed by a broker or consumer does not disappear when the database rolls back.
- A file written to the filesystem is not deleted by a database `ROLLBACK`.
- A shipment order already accepted by a carrier service is not automatically canceled when a local transaction fails.
- An HTTP request that triggered a workflow in another service cannot be reversed merely by rolling back local data.

You can write a compensating action to remediate the aftermath, but that is a new business action—not an atomic database rollback. Compensating actions can also fail or only partially recover state.

## 4. Third Limitation: Timeouts Produce Uncertain Outcomes

A difficult scenario occurs when the application sends a request to an external service and times out waiting:

~~~text
Application                      External Service
   |                                    |
   |-------- POST /payments ----------->|
   |                                    |
   |                         Request received and processed
   |                                    |
   |<--- Response lost or delayed ------X
   |
   +-- Application receives timeout
~~~

A timeout only indicates that the application did not receive a response within the allowed window. It does not prove that the external service failed to execute the action.

If the application immediately retries with a fresh request, the following can happen:

- The first request was already processed, though its response was lost.
- The retry request is processed a second time.
- The user is charged twice, or the system creates two shipments, two tickets, or two notifications.

This is why three outcomes must be distinguished:

- **Confirmed success:** a response was received confirming the operation succeeded.
- **Confirmed failure:** the service returned a result indicating the operation was not performed.
- **Uncertain outcome:** a timeout, connection drop, or error occurred before the application learned the final outcome.

Do not treat the third state as a definite failure. The application must query the transaction status or retry using the same idempotency key according to the service's contract.

## 5. Fourth Limitation: Cannot Both Hold 2PL Locks and Wait Indefinitely to Ensure All Systems Succeed Together

A transaction might try to hold locks while waiting for all external services to respond. That creates the impression that database changes only commit once everything has succeeded. Yet if a service is slow, the system pays the price in prolonged lock waits and held connections.

If the application releases locks early to avoid waiting, it faces a different problem: underlying data may change while the external service is processing. By the time the application returns, its original assumptions may no longer hold.

For example, the application checks that one spot remains in a class, then calls a billing service. If the transaction releases its lock and another request claims that final spot before the first request finishes, the application must handle the case where both parties may have already processed payment.

Therefore, simply moving HTTP calls outside the transaction is not enough. The application needs a business workflow with intermediate states and explicit rules for reservation, confirmation, cancellation, or compensation.

A useful perspective:

| Approach | Problem Still Requiring Resolution |
|---|---|
| Hold transaction during service call | Locks and connections held too long; external action still cannot roll back with the database |
| Commit first, then call service | Process may crash after commit before calling the service |
| Release locks and continue processing | Data may be modified by another transaction during the gap |
| Use distributed transactions | Works only when all participants support the protocol and join the transaction |

No 2PL variant solves all of these problems on its own, because external systems sit outside the lock manager's boundary.

## 6. Common Design: Separate the Database Transaction from External Calls

A common design pattern is to let the database transaction finish quickly, record the intent of work to be performed, and then execute external I/O asynchronously via a worker.

Order workflow example:

1. The database transaction validates business conditions, creates the order in **PENDING_PAYMENT** status, and writes an event record to be dispatched.
2. The transaction commits, releasing its locks.
3. A worker reads the event and calls the Payment API.
4. The worker records the payment outcome in the database in another short transaction.
5. The order transitions to **PAID** or **PAYMENT_FAILED** based on the confirmed result.

~~~text
API Request
    |
    v
Database transaction A
    |
    +-- Create Order: PENDING_PAYMENT
    |
    +-- Create Outbox event: PaymentRequested
    |
    +-- COMMIT
             |
             v
       Outbox Worker
             |
             +-- Call Payment API
             |
             +-- Receive result
             |
             v
Database transaction B
    |
    +-- Update Payment/Order
    |
    +-- COMMIT
~~~

This approach shortens how long database locks are held. However, it requires a reliable event-delivery mechanism and safe handling of duplicate deliveries.

### 6.1. Transactional Outbox

The Transactional Outbox pattern stores events to be published inside the same database transaction as the business state change.

Example:

~~~sql
BEGIN;

INSERT INTO orders (order_id, status, total_amount)
VALUES (1001, 'PENDING_PAYMENT', 500000);

INSERT INTO outbox_events (event_id, event_type, aggregate_id, payload, status)
VALUES (
    'evt-1001',
    'PaymentRequested',
    '1001',
    '{"orderId":1001,"amount":500000}',
    'PENDING'
);

COMMIT;
~~~

Both changes commit together:

- If the transaction rolls back, neither the order nor the outbox event is persisted.
- If the transaction commits, both the order and the pending processing request exist.

A worker reads unprocessed outbox records and dispatches them to the target service. This eliminates the dangerous gap between committing business data and attempting to publish an event.

However, an Outbox does not make HTTP requests or message delivery exactly-once. The worker may send successfully but crash before marking the event as processed. Upon restart, it may send the event again. Therefore, the receiving side still needs safe duplicate handling.

### 6.2. Idempotency on the Receiving Service

An idempotent operation can be executed repeatedly with the same business effect as executing it once, according to the operation's contract.

The application can generate a unique key per business intent, such as **payment-order-1001**, and send that key on every retry. The receiving service stores the key alongside the processed result. Upon receiving the same key again, the service returns the prior result or recognizes the request as already processed rather than creating a new charge.

~~~text
Attempt 1:
    Idempotency-Key: payment-order-1001
    -> Provider creates transaction P-778
    -> Response is lost

Retry attempt:
    Idempotency-Key: payment-order-1001
    -> Provider recognizes key was already processed
    -> Returns result of transaction P-778
    -> Does not create a second charge
~~~

The idempotency key must remain stable across retries of the same business intent. Never generate a new key per retry, as that causes the receiving service to treat each request as a separate operation.

Idempotency must also be supported and properly enforced by the receiving service. If an API lacks this mechanism, the application must rely on transaction lookup, reconciliation, or another protective workflow per the provider's contract.

## 7. Multi-Step Workflows: Using Sagas and Compensating Actions

For workflows spanning multiple services—such as order placement, payment, and shipment creation—you cannot assume all services participate in a single database transaction.

A **Saga** models the workflow as a sequence of local steps. Each step commits within its own system. If a later step fails, the workflow can run **compensating actions** to return the business process to an acceptable state.

Example:

| Step | Forward Action | Possible Compensating Action |
|---|---|---|
| 1 | Create order in pending state | Cancel order |
| 2 | Reserve or deduct inventory | Restore inventory or release reservation |
| 3 | Capture payment | Issue refund |
| 4 | Create shipment | Cancel shipment if carrier allows |

General flow:

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Process payment
    |
    v
Create shipment
    |
    +---- All succeed -----------> Order COMPLETED
    |
    +---- A step fails
                |
                v
         Run compensating steps
                |
                v
         Order COMPENSATING
                |
                +---- Compensation succeeds ---> Order CANCELLED
                |
                +---- Compensation fails ------> Order NEEDS_REVIEW
~~~

A Saga does not provide atomic rollback like a database transaction. Charging and then refunding money may still incur fees, settlement delays, or audit trails. A carrier may have already accepted the shipment and refuse cancellation. Therefore, compensating actions must be defined by business rules, be retryable, be idempotent, and have explicit states for tracking.

Sagas fit workflows that must progress across multiple independent services and can tolerate intermediate states. They require explicit design for state machines, timeouts, retries, reconciliation, and compensation handling.

## 8. Preserving Correctness Without Holding Locks Across External Calls

When a transaction ends before calling a service, data can change before the worker processes the result. The application must choose protection mechanisms suited to the domain.

### 8.1. Intermediate States and Time-Bounded Reservations

For inventory or seat bookings, you can create a time-bounded reservation instead of keeping a database transaction open while waiting for payment.

Example:

~~~sql
BEGIN;

UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;

-- Application checks affected row count.
-- If equal to 1, create a time-bounded reservation.
INSERT INTO reservations (reservation_id, product_id, status, expires_at)
VALUES ('res-1001', 42, 'HELD', CURRENT_TIMESTAMP + INTERVAL '10' MINUTE);

COMMIT;
~~~

The SQL above is illustrative; interval syntax and how atomicity is ensured between the inventory update and reservation depend on the DBMS. In production implementations, both operations must reside in the same transaction and the application must verify the update succeeded.

A worker can call the payment service after the transaction commits. If payment succeeds, the reservation is confirmed. If payment fails or expires, a separate transaction releases the held quantity.

A reservation is a time-bounded business state—not a database lock held for several minutes. The system must carefully handle expiration racing with payment confirmation so a confirmed reservation is never inadvertently released.

### 8.2. Optimistic Locking and Version Columns

If an application reads data, calls an external service, and then returns to update, the data may have changed in the meantime. A version column helps detect this.

~~~sql
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = 1001
  AND status = 'PENDING_PAYMENT'
  AND version = 7;
~~~

If the affected row count is 0, either the status or version changed from the initial assumption. The application must re-read and decide how to proceed rather than overwriting a newer change.

Optimistic locking detects update conflicts. It does not automatically reverse funds already captured by an external service. If payment succeeded but the status update failed, the workflow still needs to look up the transaction, retry the update, or execute compensation according to business rules.

### 8.3. Recording Outcomes and Reconciliation

For operations with uncertain outcomes, systems should store the provider's reference ID, idempotency key, and processing status. A reconciliation job can query transactions stuck in **UNKNOWN** or **PENDING_CONFIRMATION** to determine their final outcome.

Do not immediately transition a timed-out transaction to **FAILED** if the provider has not confirmed failure. Intermediate states help prevent the application from repeating an action that may have already succeeded.

## 9. When Are Distributed Transactions Appropriate?

Two-Phase Commit (2PC) is a protocol for coordinating commits across multiple participants that support distributed transactions. A coordinator asks participants to prepare to commit, and then decides to commit or abort based on preparation results.

2PC can enable multiple resource managers to participate in a single transaction if they support the protocol and are configured properly. However, a typical REST API, an email-sending operation, or a filesystem does not automatically become a 2PC participant merely because an application calls it while a database transaction is open.

Even when 2PC is available, systems must weigh:

- Whether all participants truly support the same protocol and compatible transaction managers.
- Coordination overhead, configuration, operations, and recovery when the coordinator fails.
- The risk of transactions remaining stuck in a prepared state while awaiting a decision.
- Resources staying locked or reserved longer during coordination.
- Whether external systems meet transactional and business consistency requirements.

2PC fits scenarios requiring atomic commits across resource managers that natively support distributed transactions and where the operational cost of that model is acceptable. For independent HTTP services, Outbox, idempotency, and Saga are usually more practical.

## 10. Choosing a Design by External Operation Type

| Operation | Primary Risk | Typically Appropriate Approach |
|---|---|---|
| Send confirmation email | Email may be sent even if DB rolls back; retries may send duplicates | Outbox, stable event ID, duplicate-safe handling |
| Publish message | Broker may receive message even if worker fails to record send | Transactional Outbox and idempotent consumers |
| Capture payment | Timeout leaves outcome uncertain; retries may double-charge | Idempotency key, transaction lookup, Outbox, Saga, and reconciliation |
| Create shipment | Carrier may have created shipment even if response was lost | Idempotency, lookup by request ID, cancellation API if supported |
| Write file | File may exist even if DB transaction rolls back | Write temporary file, confirm via DB state, cleanup job or reconciliation |
| Call external read service | External result may change while transaction is open | Call outside transaction if appropriate; clarify snapshot and version requirements |
| Update another system | Two systems may diverge if one side fails | Outbox, Saga, retries, and reconciliation workflows |

No single pattern fits every type of I/O. Choose based on retryability, reversibility of the action, consistency requirements, and the target system's API contract.

## 11. Practical Design Principles

When a use case both updates a database and calls an external service, ask these questions in order:

1. **Which operations truly must be atomic inside the database?** Place related data changes in a single short transaction.
2. **Can the intent be recorded before calling the service?** If so, persist an outbox event or pending state in the same transaction as the business data.
3. **What if the application crashes after commit?** Ensure a worker can resume processing from the persisted state.
4. **What if the service processed the request but the response was lost?** Require an idempotency key or lookup by reference ID.
5. **What should business logic do if a downstream step fails?** Define compensating actions, intermediate states, and escalation handling if compensation fails.
6. **Can data change while waiting?** Use reservations, version columns, or conditional updates to verify assumptions still hold.
7. **Is reconciliation needed?** For payments, shipping, and operations with financial or operational impact, build mechanisms to detect state divergence across systems.

A database transaction should hold locks only as long as necessary to protect its own data modifications. Network calls and user waits should generally be modeled as distinct business steps with explicit states and recovery paths.

## Conclusion

2PL helps a database control conflicts between transactions over resources managed by the database. When a transaction includes operations outside the database, two limitations emerge: external wait times can prolong lock retention, and a database rollback cannot undo actions already executed by another system.

A sound design typically splits workflows into short database transactions, persists events or pending states, and delegates external I/O to workers. Transactional Outbox prevents dropping intended events; idempotency enables safe retries; Sagas and compensating actions handle multi-step workflows; reservations and version columns protect business invariants without holding locks across waits.

Treat these mechanisms as complementary. 2PL protects data-access correctness inside the database; the application must add protocols and business states to coordinate systems beyond that boundary.
