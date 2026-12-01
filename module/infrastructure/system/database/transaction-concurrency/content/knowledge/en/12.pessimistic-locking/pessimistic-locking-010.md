# Avoiding Holding Locks While Waiting for Users, Networks, or External Services

A transaction should hold locks only for the brief time needed to read, check, and write data. If a transaction remains open while the application waits for a user to think, waits for a network response, or waits on an external service, locks can stay held even while the database is doing no useful work. Other transactions must wait, database connections remain tied up, and the likelihood of deadlocks or timeouts rises.

A key principle is **never span a transaction across a wait outside the database's control**. Complete one consistent write step and `COMMIT`, perform the waiting outside the transaction, and then open a new transaction to confirm and persist the outcome. When data needs protection during the waiting interval, use versioning, business states, time-bounded reservations, or a durable workflow.

## 1. Why Does Wait Time Make Locks Problematic?

Locks allow the database to coordinate transactions reading and writing the same resources. A transaction updating a record typically needs locks to protect its changes from conflicting operations. In many DBMSs, write locks are held until the transaction runs `COMMIT` or `ROLLBACK`.

Suppose a request performs these steps:

1. Open a transaction.
2. Read and lock an order.
3. Call a payment service over HTTP.
4. Wait for the payment service response.
5. Update the order status.
6. `COMMIT`.

While steps 3 and 4 run, the database cannot unilaterally release locks that the transaction still needs to protect consistency. A normal network request may take hundreds of milliseconds; when a service slows down or retries, duration can grow to many seconds. If a user must confirm something, wait times can reach several minutes.

~~~text
A transaction spanning an external service call

Database transaction T1
+-------------------------------------------------------------+
| BEGIN                                                       |
| SELECT ... FOR UPDATE                                       |
|                                                             |
| Holds locks                                                 |
|          Call Payment API                                   |
|          Wait on network / timeout / retry                  |
|          <-------------------------                         |
|                                                             |
| UPDATE Order                                                |
| COMMIT                                                      |
+-------------------------------------------------------------+
        |
        +---- Another transaction wanting to update the same
              data must wait for T1 to finish
~~~

Lock hold duration now includes time when the application is not interacting with the database at all. This is an unnecessary cost imposed on contending transactions.

### Common Consequences

**Prolonged blocking.** Other transactions may have to wait for locks on the same row, page, index range, or table. A short query can stall simply because the lock-holding transaction is waiting on an HTTP response.

**Reduced throughput.** The database completes fewer transactions per unit of time. As concurrent requests grow, lock wait queues grow too.

**Cascading latency.** Blocked requests can keep holding application-tier resources, tying up worker threads and connections from the connection pool. Subsequent requests must then wait on both the database and the application.

**Higher deadlock risk.** The longer a transaction lasts, the more opportunities it has to overlap with other transactions acquiring locks in different orders. Waiting long does not create a deadlock by itself, yet it widens the window during which a wait cycle can form.

**Higher risk of timeouts and duplicate retries.** The application may time out waiting on the database or external service. Without distinguishing a request timeout from the actual business outcome, retries can create duplicate operations.

**Wasted connections and memory.** An open transaction typically holds a database connection or at least session resources. Snapshots/undo versions may also have to be retained longer depending on the DBMS and isolation level.

## 2. Never Hold a Transaction While Waiting for Users

A common design mistake is opening a transaction when a user starts editing a form, locking the data row, and keeping the transaction open until the user clicks Save.

Example to avoid:

~~~sql
BEGIN TRANSACTION;

SELECT *
FROM dbo.Product WITH (UPDLOCK, HOLDLOCK)
WHERE ProductId = 42;

-- The application returns data to the browser.
-- The user thinks, edits the form, or leaves the screen.
-- Transaction and locks stay open.

UPDATE dbo.Product
SET Price = 120000
WHERE ProductId = 42;

COMMIT TRANSACTION;
~~~

A user may take minutes to type, switch tabs, or lose connectivity. The database should not hold locks throughout that entire period.

### 2.1. Using Optimistic Concurrency with a Version Column

A common approach is reading the data and its version in a short operation, ending the transaction, and sending the version along with the updated data when the user saves.

For example, the `Product` table has a `Version` column:

~~~sql
SELECT ProductId, Price, Version
FROM dbo.Product
WHERE ProductId = 42;
~~~

Suppose the application receives:

~~~text
ProductId = 42
Price     = 100000
Version   = 7
~~~

The user edits `Price` while no database transaction is held open. When the user clicks Save, the application updates only if the version is still 7:

~~~sql
UPDATE dbo.Product
SET Price = @newPrice,
    Version = Version + 1
WHERE ProductId = @productId
  AND Version = @versionRead;
~~~

The application checks the affected row count:

- One row updated: the version matched; the change was applied.
- Zero rows updated: the record was deleted or someone else updated it first. The application must reload the data, report a conflict, or apply an appropriate merge policy.

Updating the data and incrementing the version must happen in the same `UPDATE` statement. That way, two requests both submitting version 7 cannot both succeed: the first request increments the version to 8, and the second no longer matches the predicate.

In SQL Server, the `rowversion` data type can be used instead of an incrementing integer. The application stores the binary value read and includes it in the `WHERE` clause when updating.

### 2.2. What Version Checks Solve and What They Do Not

A version check protects the updated record from overwriting a newer version. It fits edit forms, configurations, profiles, and operations involving user think time.

If a business decision depends on multiple rows, a single version may not suffice. For example, a user may only take leave if at least one other staff member remains on duty. Two requests could read the same staff count and update two different rows. In that case, protect the invariant using `SERIALIZABLE`, a guard row, an appropriate constraint, or an atomic update on a summary row.

Do not use a version check as a substitute for designing concurrency rules across the entire business workflow.

## 3. Never Hold Locks During Network or External Service Calls

The following operations generally do not belong inside a database transaction:

- Calling REST, GraphQL, SOAP, or RPC APIs.
- Sending requests to a payment gateway.
- Calling email, SMS, or notification services.
- Waiting on a message broker, queue, or another worker.
- Reading files from remote storage systems.
- Waiting on authentication, identity, or approval services.
- Waiting for user confirmation of a business step.

These operations have latency and failure modes outside the database's control. Running them while holding locks ties lock lifetime to networks and external services.

### 3.1. Payment Gateway Call Example

Risky design:

~~~text
BEGIN
  Lock Order
  Check amount
  Call Payment Provider
  Wait for response
  If succeeded: update PAID
COMMIT
~~~

If the payment gateway takes 8 seconds to respond, the lock may stay held for most of those 8 seconds. If the service times out and the application retries three times inside the transaction, lock hold duration grows even longer.

A timeout also does not prove the payment failed. The provider may have processed the payment while the response was lost in transit. If the application calls again with a new request, the customer could be charged twice.

A better design splits the work into steps with explicit states.

~~~text
Transaction A — record payment intent
  BEGIN
    Check Order
    Create PaymentAttempt with status PENDING
    Save idempotency key
    Write outbound event (outbox)
  COMMIT

Outside transaction
  Worker reads outbox
  Calls Payment Provider with idempotency key
  Receives outcome or queries transaction status

Transaction B — record outcome
  BEGIN
    Read PaymentAttempt
    Verify status and attempt id
    Conditionally update outcome
    Update Order if appropriate
  COMMIT
~~~

The database only holds locks during two brief write segments. The provider call executes when no database transaction is held open for that request.

### 3.2. Idempotency Keys and Ambiguous Outcomes

When calling an external service, the application should generate a stable idempotency key for each business attempt, such as a `PaymentAttemptId`. If the request times out, retries must reuse the exact same key per the provider's contract.

Timeout handling flow:

1. Do not assume the provider failed.
2. Check the `PaymentAttempt` status in the database.
3. If the provider supports querying by idempotency key or transaction ID, query the status.
4. If retrying, resend the same idempotency key so the provider can detect duplicate requests.
5. Persist the outcome in the database using a new transaction and appropriate state predicates.

An idempotency key does not automatically guarantee every external service supports deduplication. Understand key retention policies, expiration windows, concurrent-request handling, and status lookup mechanisms of the integrated service.

### 3.3. Use Transactional Outbox When Emitting Events After COMMIT

If a database change must trigger a message or external service call, there is a gap between the two systems:

- Sending the message before `COMMIT`: the message might be processed even if the database transaction later rolls back.
- `COMMIT` first and then send the message: the application might crash after `COMMIT` but before sending, losing the event.

Transactional Outbox closes this gap by persisting both the business change and the outbound event in **the same database transaction**.

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.Orders
SET Status = 'PAYMENT_PENDING'
WHERE OrderId = @orderId
  AND Status = 'CREATED';

INSERT INTO dbo.Outbox
    (EventId, EventType, AggregateId, Payload, CreatedAt)
VALUES
    (@eventId, 'PaymentRequested', @orderId, @payload, SYSUTCDATETIME());

COMMIT TRANSACTION;
~~~

After `COMMIT`, a separate publisher/worker reads unsent `Outbox` rows and dispatches messages to the broker or external service. The worker does not hold a database transaction while waiting on the network:

1. Claim a batch of events in a short transaction.
2. `COMMIT` the claim or persist a lease.
3. Send messages outside the transaction.
4. Open another short transaction to mark them sent if successful.

If the publisher succeeds in sending but crashes before marking them sent, the event may be resent. Therefore, consumers must be idempotent using `EventId` or a stable business key. An outbox generally guarantees replayability and at-least-once delivery; it does not by itself create end-to-end exactly-once delivery.

Do not hold locks on Outbox rows while calling the broker. Use claim states, expiring leases, or an appropriate worker mechanism so another worker can take over if the current worker fails.

## 4. Separating Transactions from Service Calls in Spring

A Spring method annotated with `@Transactional` wraps the entire method body. If the method reads data, invokes an HTTP client, and then updates the database, the transaction typically stays open throughout the entire HTTP call.

Risky example:

~~~java
@Service
public class OrderService {

    @Transactional
    public void pay(Long orderId) {
        Order order = orderRepository.findForUpdate(orderId);

        PaymentResult result =
            paymentClient.charge(order.getAmount());

        order.markPaid(result.transactionId());
    }
}
~~~

Even though the Java thread runs no SQL while waiting for HTTP, the transaction remains open. Acquired locks may remain held and a connection from the pool stays occupied.

### 4.1. Moving Writes into Short Transactional Methods

You can structure an orchestrating service without `@Transactional` at the outer method level. It calls separate database operations while the network call occurs between the two transactions:

~~~java
@Service
public class PaymentCoordinator {

    private final PaymentTransactionService transactions;
    private final PaymentGateway paymentGateway;

    public PaymentCoordinator(
            PaymentTransactionService transactions,
            PaymentGateway paymentGateway) {
        this.transactions = transactions;
        this.paymentGateway = paymentGateway;
    }

    public void processPayment(Long orderId) {
        PaymentCommand command =
            transactions.createPaymentAttempt(orderId);

        PaymentResult result = paymentGateway.charge(
            command.amount(),
            command.idempotencyKey()
        );

        transactions.recordPaymentResult(
            command.attemptId(),
            result
        );
    }
}
~~~

Database service:

~~~java
@Service
public class PaymentTransactionService {

    @Transactional
    public PaymentCommand createPaymentAttempt(Long orderId) {
        // Check Order status.
        // Create PENDING PaymentAttempt and idempotency key.
        // Write outbox if workflow uses a worker.
        // Return command after transaction COMMIT.
    }

    @Transactional
    public void recordPaymentResult(
            Long attemptId,
            PaymentResult result) {
        // Read attempt.
        // Check that attempt is still in a valid state.
        // Persist outcome using state/version predicates.
        // Update Order within the same transaction.
    }
}
~~~

This is an illustrative structure. In a real application, handle provider errors, ambiguous timeouts, retries, late callbacks, and duplicate events. If using an Outbox for asynchronous processing, the worker handles the provider call and persists the result following the same principle.

Transactional methods should be invoked through the proper Spring bean/proxy so the transaction interceptor executes. Self-invocation inside the same object may bypass the proxy under default proxy configuration. Verify actual transaction boundaries rather than merely looking at annotation placement.

Do not use `REQUIRES_NEW` propagation just to wrap an HTTP call. `REQUIRES_NEW` starts a new transaction; if that transaction spans the network call, it still holds a transaction and resources while waiting.

## 5. Waiting for Approvals or Multi-Step Workflows: Use Business States

A workflow may take hours or days:

- An order waiting for manager approval.
- An application waiting for a user to upload documents.
- A refund request waiting for vendor confirmation.
- A booking waiting for a user to pick a time slot.
- An account awaiting identity verification.

Never open a transaction and lock a record until the user or external party finishes. Persist intermediate states so the database reflects progress.

Example order lifecycle:

~~~text
CREATED
   |
   v
PENDING_APPROVAL
   |
   +---- approver accepts ----> APPROVED
   |
   +---- approver rejects ----> REJECTED
   |
   +---- expires -------------> EXPIRED
~~~

Each state transition is a short transaction:

~~~sql
UPDATE dbo.Orders
SET Status = 'APPROVED',
    ApprovedBy = @userId,
    ApprovedAt = SYSUTCDATETIME(),
    Version = Version + 1
WHERE OrderId = @orderId
  AND Status = 'PENDING_APPROVAL'
  AND Version = @versionRead;
~~~

If zero rows are updated, the status already changed, the version is stale, or another user already processed the request. The application re-reads current state and returns an appropriate message.

This lets multiple requests observe `PENDING_APPROVAL` concurrently without holding locks throughout the approval wait.

### 5.1. Using Leases or Expirations for Temporarily Held Resources

Some workflows need to hold capacity while waiting for a user or external service, such as:

- Holding a seat while the user enters payment details.
- Holding inventory quantity while waiting on a payment gateway.
- Holding an appointment slot for a few minutes.

This is where a **time-bounded reservation (lease)** is needed instead of holding a transaction and locks continuously.

A short transaction can:

1. Check available quantity or slot.
2. Decrement available quantity or mark the reservation.
3. Record `ReservationId`, `HELD` status, and expiration timestamp.
4. `COMMIT`.

Example deducting available quantity and creating a reservation in the same transaction:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.Inventory
SET AvailableQuantity = AvailableQuantity - @quantity
WHERE ProductId = @productId
  AND AvailableQuantity >= @quantity;

IF @@ROWCOUNT = 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50002, 'Insufficient inventory.', 1;
END;

INSERT INTO dbo.InventoryReservation
    (ReservationId, ProductId, Quantity, Status, ExpiresAt)
VALUES
    (@reservationId, @productId, @quantity, 'HELD',
     DATEADD(minute, 10, SYSUTCDATETIME()));

COMMIT TRANSACTION;
~~~

After `COMMIT`, the user can proceed with payment without holding database locks. If payment succeeds, a short transaction transitions the reservation from `HELD` to `CONFIRMED`. If it fails or expires, another transaction releases the quantity.

Ensure the release operation is idempotent: only restore the quantity if the reservation actually transitions from `HELD` to `EXPIRED` or `RELEASED`. If two workers process the expiration concurrently, only one worker may succeed in transitioning the status.

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.InventoryReservation
SET Status = 'EXPIRED'
WHERE ReservationId = @reservationId
  AND Status = 'HELD'
  AND ExpiresAt <= SYSUTCDATETIME();

IF @@ROWCOUNT = 1
BEGIN
    UPDATE dbo.Inventory
    SET AvailableQuantity = AvailableQuantity + @quantity
    WHERE ProductId = @productId;
END;

COMMIT TRANSACTION;
~~~

In practice, `quantity` and `productId` should be read from the identified reservation inside the same transaction or verified using appropriate locks/predicates. Do not accept arbitrary refund quantities from the client. Expiration checks should rely on the database clock or a unified time source to avoid clock skew across application instances.

A lease may expire right as the external service succeeds and its callback arrives late. Therefore, define clear precedence between `CONFIRMED` and `EXPIRED`, check provider state, and design compensation if payment was captured after the reservation ceased to be valid.

## 6. Choosing a Strategy by Wait Type

| Scenario | Suitable design | What to protect |
|---|---|---|
| User opens a form and saves minutes later | Long-lock-free read; send version on Save | Prevent overwriting a newer version |
| Calling a payment API or external service | `PaymentAttempt`, idempotency key, short transactions before and after call | No locks held while waiting; handle ambiguous timeouts |
| Sending a message after database write | Transactional Outbox and idempotent consumers | No lost events between `COMMIT` and publish |
| Waiting for multi-step approvals | `PENDING`/`APPROVED`/`REJECTED` statuses and conditional transitions | Prevent double processing or invalid transitions |
| Holding seats, stock, or slots briefly | Reservation with lease and expiration timestamp | Release resource exactly once |
| Long workflow spanning multiple services | Saga or durable workflow | Retries, timeouts, and compensating actions |

No single pattern fits every workflow. Choose based on consistency requirements, expected wait durations, retryability, and how to handle when one step succeeds while a subsequent step fails.

## 7. Sagas and Compensating Actions for Long Workflows

When a workflow spans multiple services or transactions, it cannot always be collapsed into one database transaction. One design approach is a Saga: split the workflow into local steps, each committing independently with a compensating action if a later step fails.

Order placement example:

~~~text
1. Create PENDING Order
       |
       v
2. Reserve Inventory
       |
       v
3. Charge Payment
       |
       v
4. Confirm Order
~~~

If payment capture fails, the workflow can release the inventory reservation and move the Order to `PAYMENT_FAILED`. If the provider captured payment but the response was lost, the workflow must query transaction status using the idempotency key before deciding whether to retry or refund.

Sagas do not provide atomic rollback across all services. A compensating action is itself a new business operation that can fail and also requires retries. Consequently, each step needs durable state, stable identifiers, and duplicate-event handling.

## 8. Techniques Not to Use to Mask Overly Long Transactions

### 8.1. Simply Increasing Timeouts

Raising command timeouts, HTTP timeouts, or lock timeouts may allow requests to wait longer. It does not shorten lock hold duration. If a transaction stays open while waiting on an external service, increasing timeouts can actually prolong blocking.

Timeouts should bound the wait time of individual external calls, while the database transaction still finishes before that wait begins.

### 8.2. Using Lock Hints to Force Narrower Locks

`ROWLOCK`, `UPDLOCK`, `HOLDLOCK`, or similar hints have DBMS- and isolation-level-dependent semantics. They do not turn a transaction spanning an HTTP call into a short transaction.

- `ROWLOCK` is not a guarantee that the engine will avoid lock escalation.
- `UPDLOCK` can hold update locks longer if the transaction has not ended.
- `HOLDLOCK` can extend protection duration until transaction end.
- `NOWAIT` only alters behavior when a lock cannot be acquired; it does not speed up network calls.
- `SKIP LOCKED` fits certain worker queues, yet skips held records and requires fairness and retry design.

Choose lock hints only when you understand the exact semantics required. Never use them to compensate for flawed transaction boundaries.

### 8.3. Splitting SQL Statements While Keeping the Transaction Open

A loop of small `UPDATE`s can still retain all locks until the end if the entire loop resides inside a single transaction. To release locks between batches, each batch must have its own `COMMIT` boundary and business rules must tolerate partial progress.

### 8.4. Using Distributed Transactions Just to Wrap an HTTP Call

Distributed transactions or XA can coordinate certain resources supporting the protocol, but not every REST API, payment gateway, or SaaS service can participate. It also adds operational complexity and is not a default way to turn a slow network workflow into an atomic operation.

For external services without shared transaction support, use durable state, idempotency, outboxes, and sagas as appropriate.

## 9. Diagnosing Transactions Holding Locks Too Long

When abnormal blocking occurs, find the transaction holding locks longest and identify what it is waiting on.

Useful questions:

1. When did the transaction start and how long has it been open?
2. Which locks does the session hold?
3. Is that session waiting on HTTP, RPC, a message broker, or user input?
4. Does the connection pool have many connections in an open-transaction state?
5. Are many requests blocked behind the same blocker?
6. Are timeouts or retries keeping the transaction alive longer?

### 9.1. PostgreSQL: Inspecting Long-Running Transactions

~~~sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Pay attention to transactions in the `idle in transaction` state: the application sent statements and left the transaction open without currently running SQL. A session staying `idle in transaction` for long can still retain locks and needed snapshots.

### 9.2. SQL Server: Inspecting Blocked Requests

~~~sql
SELECT
    session_id,
    blocking_session_id,
    status,
    wait_type,
    wait_time,
    wait_resource,
    command
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

The output shows waiting sessions and their immediate blocking session at query time. Combine this with open transaction info, most recent SQL executed, and application logs to see whether the blocker is waiting on an external service.

### 9.3. Monitoring the Application Layer Too

Looking solely at DMVs or database logs may not be enough. Also record:

- Transaction start/end timestamps.
- Duration of each HTTP/RPC call.
- Transaction or request correlation IDs.
- Connection pool active/idle/pending counts.
- Counts of timeouts, retries, and ambiguous outcomes.
- Counts of `idle in transaction` transactions.
- Lock wait duration and blocking chains.

Use correlation IDs to link application requests with database sessions, while avoiding logging tokens, passwords, sensitive payment details, or full personal payloads.

## 10. Process for Designing Short Transactions

When designing an operation that may wait for users or external services, split it into these steps:

1. **Identify data requiring protection.** List rows, invariants, and business states to check.
2. **Open a short transaction.** Read, check, and persist needed state; use version or conditional updates to detect concurrent changes.
3. **`COMMIT` before waiting.** Release locks and return the connection to the pool along transaction boundaries.
4. **Perform external work.** Call services, wait for users, publish messages, or process files with appropriate timeouts and idempotency.
5. **Open a new transaction to finalize.** Read current state, check attempt/version, and persist the outcome via conditional state transitions.
6. **Handle recoverable failures.** Apply retries, outboxes, leases, or compensating actions according to business rules.

Not every operation needs all six steps. The core idea is never keeping a transaction open just to preserve an assumption while waiting. Persist that assumption as a version, state, or reservation that the database can re-verify when work resumes.

## 11. Principles to Remember

- Write locks are generally held until `COMMIT` or `ROLLBACK`; external waits can stretch lock hold times.
- Never hold transactions open while users think, fill forms, or await approvals.
- Never call HTTP/RPC, payment gateways, email services, or message brokers while holding database locks.
- Use optimistic concurrency and version checks when users submit edits after a delay.
- Use business states, idempotency keys, and short transactions before and after external service calls.
- Use Transactional Outbox when events must be stored atomically with database changes; consumers must still handle duplicate messages.
- Use time-bounded reservations when holding resources temporarily without keeping transactions open.
- Use Sagas and compensating actions for long workflows spanning multiple services.
- Increasing timeouts or changing lock hints cannot fix overly broad transaction boundaries.
- Monitor transaction age, blocking chains, `idle-in-transaction` counts, and external call durations to find root causes.

The database should protect a modification only for the duration required to perform and confirm it. When the application must wait on a person or another system, finish the transaction, persist enough state to resume safely, and open a new transaction once the outcome arrives. This organization reduces blocking, keeps connection pools healthy, and makes timeouts, retries, and incident handling far easier to control.
