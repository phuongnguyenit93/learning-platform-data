# Preventing Failure Propagation and Keeping State Consistent

Suppose a user orders a product with only one unit left in stock. The system deducts inventory, calls the payment gateway, updates the order status, and sends a notification. If the payment gateway is slow or a data-saving statement fails mid-way, what happens? The order might be marked successful without payment; inventory might be deducted twice; or an external service failure could leave the entire request hanging.

**Code reliability is not just about producing fewer bugs; it is also the ability to limit the impact of failures and keep data in a valid state when errors occur.** This is a core quality in `CODE_QUALITY_FUNDAMENTALS`: reliable code must make business invariants, failure boundaries, and recovery behavior clear to maintainers. These practices also make code easier to understand and change without triggering cascading failures.

After this lesson, you will be able to:

- Identify failure propagation across components and inconsistent state caused by partial processing.
- Define invariants and boundaries that must be protected when updating data.
- Apply input validation, transactions, timeouts, dependency isolation, and deliberate error handling.
- Understand the role and limits of retries, idempotency, outbox, and compensation mechanisms.
- Write test scenarios to confirm the system still behaves properly when a step fails.

## 1. Two Forms of Harm to Prevent

### Failure propagation

Failure propagation occurs when an incident in component A prevents unrelated components from doing their jobs. For example:

1. The email service responds very slowly.
2. The order-creation thread waits synchronously on sending email, with no timeout.
3. Request-handling threads become increasingly occupied.
4. The system runs out of resources to accept new orders, even though the database and ordering rules are still healthy.

The initial issue in a secondary feature becomes an outage of the primary feature. Common forms of propagation include cascading timeouts, thread/connection exhaustion, unbounded queue growth, retry storms, runtime exceptions propagating unchecked across layers without proper handling, and corrupted data flowing into other systems.

### Inconsistent state

Inconsistent state is a state that violates rules the system must uphold. Examples:

- Remaining stock is `-1` even though the application forbids selling beyond available quantity.
- An order has status `PAID` with no valid payment evidence.
- Money is debited from the source account without being credited to the destination account.
- A single request ID is processed twice, creating two charge commands.

A system can become inconsistent **even when every component runs fast**: wrong update ordering, missing transactions, non-atomic concurrency checks, or unrecognized duplicate processing are enough.

| Perspective | Failure propagation | Inconsistent state |
| --- | --- | --- |
| Core question | "Does one failure drag down other features?" | "After a failure, does the data still satisfy the rules?" |
| Example | Slow email sending stalls order creation | Order is marked shipped without deducting inventory |
| Common safeguards | Timeouts, resource isolation, load limiting, controlled degradation | Invariants, transactions, valid state transitions, idempotency |
| Risk if mishandled | Widespread unavailability | Corrupted data, hard reconciliation, loss of trust |

These two issues are related but require separate analysis. A timeout prevents a call from hanging indefinitely; it **does not automatically undo** changes the call already made. A transaction ensures multiple data operations succeed or fail together; it **does not automatically protect** the application from resource exhaustion under too many concurrent requests.

## 2. Start from Invariants and Business Boundaries

An **invariant** is a condition that must hold at valid observation points in the system. Examples for inventory:

- Available quantity is non-negative.
- Each reservation request ID is recorded at most once.
- The sum of available and reserved quantities does not exceed managed supply (absent restocking/adjustment operations).

For orders:

- A `CANCELED` order cannot be shipped.
- Transitioning to `PAID` requires confirmed payment results.
- Every state change must follow allowed state transitions.

Express invariants in verifiable form rather than writing vaguely "data must be correct." From there, determine the **consistency boundary**: which changes must be accepted or rejected as a single unit?

For example, when transferring 200,000 VND between two accounts in the **same transactional database**, debiting and crediting should belong to the same transaction. Conversely, saving an order to the database and sending an email over the network involve two independent systems; a database transaction does not automatically unsend an email.

A useful review formula:

> Before the operation, which invariants must hold? After a successful operation, which invariants must hold? If **any step** fails, what states is the system allowed to be in?

Not all related data requires immediate consistency. For example, order status is a critical source of truth, whereas product view counts can be updated later. Choosing the level of consistency must derive from business requirements and the consequences of delayed synchronization.

## 3. Boundary Checks and Transparent Error Handling

Limiting error impact starts by preventing invalid data from reaching steps with side effects.

### Validate before changing state

An order operation must validate required fields, positive quantities, valid product codes, and permissions before writing the order, deducting stock, or sending notifications. Early validation clarifies the failure cause and avoids partial updates.

However, **check-then-update** can still fail under concurrent requests. Two requests may both see one item in stock and both deduct inventory. For shared data, the condition check and the write operation must be synchronized or executed atomically at the storage layer.

### Do not "swallow" errors to fake success

Example of dangerous handling:

```java
try {
    paymentGateway.charge(payment);
} catch (Exception ignored) {
    // Let the order proceed as if paid.
}
order.markPaid();
```

A payment error has been turned into a false `PAID` status. A clearer design only marks the order paid upon receiving valid confirmation; for errors with an undetermined outcome, record a pending-reconciliation status:

```text
Charge request
    |
    +-- Confirmed success --> PAID
    |
    +-- Explicitly declined --> PAYMENT_FAILED
    |
    +-- Timeout / unclear outcome --> PAYMENT_PENDING_RECONCILIATION
```

A timeout only indicates the caller did not receive a result in time. The payment gateway **may already have charged the card** before the connection dropped. Thus, you cannot conclude "not charged" from a timeout and blindly issue a new command.

### Distinguish errors by recovery approach

| Error type | Example | Typically appropriate behavior |
| --- | --- | --- |
| Invalid input | Order quantity equals 0 | Reject early, return a meaningful message |
| Business conflict | Insufficient stock | Do not partially write; return conflict result |
| Dependency temporarily unavailable | Auxiliary service disrupted | Timeout, bounded retry if operation is safe |
| External outcome unknown | Timeout after sending payment request | Keep uncertain status, query or reconcile |
| Programming/invariant bug | Impossible state encountered | Report clearly, log properly, avoid hiding with default values |

Exceptions should be handled where enough context exists to make a decision. A repository layer usually should not catch every `Exception` and return `null`, because the business layer cannot distinguish "not found" from "database down." When translating exceptions to application error types, preserve the root cause for diagnostics.

Resources like `Connection`, `ResultSet`, streams, or files must be properly closed using `try-with-resources`; avoid letting mid-way errors hold connections open indefinitely and trigger pool-exhaustion propagation.

## 4. Keeping In-Memory State Consistent on Error

Consider an inventory reservation service inside **a single Java process**. If you update `available` first and then create the reservation record, an exception while saving the record can leave inventory reduced without knowing who reserved it.

A small, verifiable design is to **prepare the complete new state and replace it atomically**:

```java
import java.util.HashMap;
import java.util.Map;

record StockState(int available, Map<String, Integer> reservations) {}

final class StockService {
    private StockState state;

    StockService(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("Stock cannot be negative");
        }
        state = new StockState(initialStock, Map.of());
    }

    public synchronized void reserve(String requestId, int quantity) {
        if (requestId == null || requestId.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        StockState current = state;
        Integer previousQuantity = current.reservations().get(requestId);

        if (previousQuantity != null) {
            if (previousQuantity != quantity) {
                throw new IllegalStateException("Request ID reused with different quantity");
            }
            return; // Same request ID and same content: do not reserve a second time.
        }

        if (current.available() < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }

        Map<String, Integer> nextReservations =
                new HashMap<>(current.reservations());
        nextReservations.put(requestId, quantity);

        StockState next = new StockState(
                current.available() - quantity,
                Map.copyOf(nextReservations)
        );
        state = next;
    }

    public synchronized int available() {
        return state.available();
    }
}
```

This snippet uses Java 17. A single reservation has three key properties:

1. **Invariant check:** requested quantity must be positive and not exceed available stock.
2. **Prepare before publishing:** create a copy of the data and a new `StockState` before assigning `state`. Ordinary exceptions during preparation leave the active state untouched.
3. **Synchronized access:** `synchronized` covers both check and update, preventing two threads from reserving beyond remaining stock.

Using `Map.copyOf` prevents external modification of the map stored in the new state. For a duplicate `requestId`, the method returns without deducting more stock; if the same ID arrives with a different quantity, it rejects because the two requests cannot be treated as one.

**Limitation:** this state lives only in memory of one object in one process. Restarting the app loses data; multiple instances do not share the same `synchronized` lock. To protect real stock across multiple servers, you need atomic mechanisms at shared storage, such as transactions and conditional update statements in the database.

## 5. Database Transactions: All-or-Nothing Updates

For two balances in the same transactional database, the goals are:

- Do not debit if the source account has insufficient balance.
- Do not debit only one side if the destination account does not exist.
- If the transaction fails before commit, changes within the transaction must be rolled back.

Java example using JDBC and a table `accounts(id, balance_vnd)`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

final class TransferService {
    private final DataSource dataSource;

    TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void transfer(long fromId, long toId, long amountVnd) throws SQLException {
        if (fromId <= 0 || toId <= 0 || fromId == toId || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE accounts SET balance_vnd = balance_vnd - ? " +
                        "WHERE id = ? AND balance_vnd >= ?")) {
                    debit.setLong(1, amountVnd);
                    debit.setLong(2, fromId);
                    debit.setLong(3, amountVnd);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Source not found or insufficient balance");
                    }
                }

                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE accounts SET balance_vnd = balance_vnd + ? " +
                        "WHERE id = ?")) {
                    credit.setLong(1, amountVnd);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException("Destination not found");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

The main ideas lie in three points:

- Both `UPDATE` statements use the **same connection and transaction**.
- The conditional deduction `balance_vnd >= ?` is evaluated by the database at update time, avoiding a `SELECT` balance check followed by an independent write in a concurrent flow.
- If any step fails, the operation throws an error and calls `rollback()`; success is only declared after `commit()`.

This example illustrates the principle; production code needs additional safeguards depending on the DBMS and requirements: bounded monetary types (such as `DECIMAL/NUMERIC`), `CHECK` constraints where supported, appropriate locking/isolation levels, deadlock and connection-error handling, transaction ledger records for reconciliation, and protection against duplicate request processing. Do not rely solely on Java-level checks to enforce concurrent invariants.

**Note on uncertain outcomes:** if the connection drops right when sending `commit()`, the application may not know whether the database committed successfully. Do not automatically rerun the transfer as a brand-new command. You need a unique request identifier and reconciliation of recorded outcomes.

A single database transaction also **does not automatically span** emails, HTTP calls, message brokers, or other databases. Holding a connection and transaction open during long network calls can lock data, tie up connections, and degrade reliability.

## 6. Controlling Error Boundaries Between Components

### 6.1. Timeout: never wait forever

Each call to an external service needs a deadline suited to the upstream request's time budget. Consider connection timeout, read/response timeout, and overall task timeout, as supported by the client library.

If a system has a 2-second budget to respond, a dependency call cannot use a 10-second timeout and still expect to meet that target. Leave time for internal processing and failure paths.

A timeout stops the caller from waiting forever, yet **does not guarantee the external work was canceled**. Distinguish "I did not receive a result" from "the other side definitely did not execute."

### 6.2. Resource limits and load isolation

A slow secondary feature must not exhaust threads, connections, or memory meant for core features. Common techniques:

- Dedicated execution pools or semaphores for high-risk calls (*bulkhead*).
- Limits on concurrent work and queue depth; fail fast under overload.
- Limits on retry counts and in-flight calls.
- Offloading non-essential side effects to monitored asynchronous work.

For example, sending confirmation emails can use a queue so order creation does not wait on the email provider. Yet the queue also needs capacity limits, a policy when full, and monitoring for unsent messages. Moving work to async **does not eliminate risk**; it shifts risk to another operational step.

### 6.3. Circuit breaker and controlled degradation

If a dependency fails repeatedly, a *circuit breaker* can temporarily stop new calls for a cooldown period and probe recovery safely. This helps when repeated failures waste resources, though thresholds, open durations, and metrics must reflect real behavior. It does not replace timeouts or proper state design.

*Graceful degradation* means preserving the portion of functionality that can still be served safely. For instance, if the product recommendation service fails, the product page can still render without recommendations. Conversely, if payment cannot be verified, **you must not assume payment succeeded** and proceed to ship.

The decision rule is: which auxiliary features can be skipped, and which features must succeed to protect business invariants?

## 7. Retry: Recovering from Transient Errors Without Duplicating Side Effects

Retries help when errors are likely transient, such as brief overload or momentary network drops. However, each retry adds load to an already struggling dependency. Unbounded retries can trigger a "retry storm," turning a minor glitch into cascading failure.

A responsible retry policy must define:

1. **Which errors are retryable:** e.g., temporary overload responses; do not retry bad input or definite business rejections.
2. **Is repeating the operation safe:** read queries and payment-creation requests have very different properties.
3. **Maximum attempts and total duration:** layers must not multiply retry counts independently without considering the total budget.
4. **Delay between attempts:** typically exponential backoff with jitter to prevent clients from retrying in lockstep.
5. **Final outcome:** once attempts are exhausted, record an appropriate status, report the error clearly, and provide reconciliation when needed.

| Operation | Is retry safe? | Reason |
| --- | --- | --- |
| Side-effect-free data read | Usually yes, within budget | Repeating reads generally creates no extra transactions |
| New payment request without dedup key | Do not blindly retry | The first attempt may have already succeeded |
| Stock reservation with durably stored unique ID | Possibly, if server truly supports idempotency | Repeats return the original request's outcome |
| Sending email | May send duplicates on retry | Must decide business tolerance for duplicates |
| Invalid input error | No | Retrying the same data does not fix the cause |

### Idempotency: repeating without re-applying side effects

An operation is *idempotent* when repeating it with the same identifier and request content has the same business effect as executing it once. Example:

```text
POST /payments
Idempotency-Key: checkout-8fa2
Amount: 200000 VND

Attempt 1: process payment and store result for key checkout-8fa2
Attempt 2: receive same key + same payload -> return stored result
Attempt 3: same key but different amount -> reject conflict
```

To guarantee this property across multiple instances, the idempotency key, status, and result must be stored **durably** on the processing side, with unique constraints and atomic operations. Checking `if (seenIds.contains(id))` in per-instance memory alone is insufficient.

Idempotency must be designed end-to-end when operations affect other systems: callers can retry, networks can drop responses, queues can redeliver, and receivers must recognize already-processed messages. "Exactly once" in the sense that duplicate delivery across systems is impossible usually cannot be assumed merely by using a message broker.

## 8. Consistency When Work Spans Multiple Systems

### The problem of publishing events after saving data

Consider these steps:

```text
1. COMMIT order to database
2. Publish OrderCreated to message broker
```

If the process crashes after step 1, the order exists yet no event is published. Reversing the order does not solve it either: if the event is published first and saving the order fails, consumers may process a non-existent order.

### Transactional outbox

A common option is saving the business record and the message record in the **same transaction in one database**:

```text
Database transaction:
  +-- INSERT orders (...)
  +-- INSERT outbox_messages (event_id, payload, status)
  +-- COMMIT

Independent worker:
  +-- Read unsent messages
  +-- Send to broker
  +-- Mark as sent

Consumer:
  +-- Use event_id to detect duplicate processing
  +-- Update its own data
```

Thanks to the transaction, either both the order and the pending event are saved, or neither is. The worker can resend on error. Yet if the broker receives the event and the worker crashes before marking it sent, the event **may be sent again**. Therefore, consumers still need safe deduplication.

Outbox improves reliability but adds operational work: workers, backlog monitoring, retries, dead-letter handling, and cleanup per retention policy. Introduce it only when there is a real need to tie data updates to event publication.

### Multi-step workflows and compensation

When a business transaction spans multiple independent services, you cannot simply use one database transaction to roll back everything. You can model the workflow with intermediate states and *compensation* actions:

```text
ORDER_CREATED
    |
    v
STOCK_RESERVED
    |
    +-- Payment succeeded --> PAID --> FULFILLMENT_READY
    |
    +-- Payment declined --> RELEASE_STOCK --> CANCELED
    |
    +-- Outcome unclear --> PAYMENT_PENDING_RECONCILIATION
```

This outlines a *Saga*-style workflow. Compensation is not "turning back time": refunds can fail or be delayed, and an email delivered to a customer cannot be recalled. The workflow must persist enough state to resume, retry under control, and reconcile when needed.

**Eventual consistency** accepts that some components update at different times while converging toward a valid state via synchronization mechanisms. This does not permit violating every invariant: critical constraints such as never overselling stock or never marking an unverified payment as paid must still be enforced at the data owner.

## 9. Explicit State Transitions to Block Business Drift

For an order workflow, define allowed state transitions. Example:

| Current state | Valid event | Next state |
| --- | --- | --- |
| `CREATED` | Stock reserved successfully | `STOCK_RESERVED` |
| `STOCK_RESERVED` | Payment confirmed | `PAID` |
| `STOCK_RESERVED` | Payment declined | `CANCEL_PENDING_RELEASE` |
| `CANCEL_PENDING_RELEASE` | Stock released successfully | `CANCELED` |
| `PAID` | Handed off to shipping successfully | `FULFILLING` |

The system must reject jumping directly from `CREATED → FULFILLING` if business rules require reservation and payment first. State `CANCEL_PENDING_RELEASE` indicates compensation work is underway; writing `CANCELED` immediately before releasing stock can hide unfinished work.

When multiple workers or requests attempt to update the same order concurrently, use concurrency controls like record versioning (*optimistic locking*), state-conditional updates, or transactions with appropriate locks. Example:

```sql
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = :order_id
  AND status = 'STOCK_RESERVED'
  AND version = :expected_version;
```

Only an updated row count of 1 confirms the transition condition matched. If it is 0, re-read and determine whether it was a duplicate request, conflict, or invalid state. This is a logical illustration: parameter syntax like `:order_id` depends on the database access library.

Do not overwrite state with unconditional updates using values sent by the client. A client may hold an old version or send the request twice after the real state has moved on.

## 10. Observing and Testing Fault Tolerance

Success-path behavior is only part of code quality. A reliable system must be tested at points where failure can occur.

### Test scenario matrix

| Failure point | What to verify |
| --- | --- |
| Invalid order data | No records created or stock deducted; clear error returned |
| Two requests reserving the last item | At most one request succeeds; stock never goes negative |
| One step in transfer transaction fails | Source account is not debited alone |
| Timeout after sending payment command | Not marked paid automatically and no uncontrolled duplicate charge sent |
| Outbox message publishing fails | Message remains stored for retry |
| Consumer receives same event twice | Business side effects are not duplicated |
| Product recommendation service goes down | Core features continue operating within acceptable load |
| Downstream capacity limit exhausted | Controlled rejection/load shedding occurs without stalling the whole app |

Basic behavioral test example for `StockService` (JUnit 5):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class StockServiceTest {
    @Test
    void rejectedReservationDoesNotChangeStock() {
        StockService stock = new StockService(2);

        assertThrows(IllegalStateException.class,
                () -> stock.reserve("order-1", 3));

        assertEquals(2, stock.available());
    }

    @Test
    void repeatedRequestIsAppliedOnce() {
        StockService stock = new StockService(3);

        stock.reserve("order-7", 2);
        stock.reserve("order-7", 2);

        assertEquals(1, stock.available());
        assertThrows(IllegalStateException.class,
                () -> stock.reserve("order-7", 1));
        assertEquals(1, stock.available());
    }
}
```

These tests verify invariants on a single thread. To evaluate contention, add concurrency tests with a synchronized starting point and verify total reserved quantity never exceeds initial stock. For real storage, use integration tests against an actual DBMS to test transactions, isolation levels, locks, and constraints; concurrency behavior cannot be inferred solely from mock unit tests.

### Logs, metrics, and tracing

When failures happen, you need enough information to identify which stage failed and whether the business operation completed:

- Propagate `requestId`, `orderId`, `eventId`, or an appropriate correlation ID across layers.
- Track timeout rates, error rates per dependency, retry counts, queue depth, unsent outbox messages, and processing latency.
- Record business state before and after key transitions, along with rejection reasons.
- Alert on backlogs or invariant violations; do not only count HTTP 500 errors.

Never log passwords, access tokens, payment card numbers, or sensitive personal data. Nor do you need to log the full exception at every layer: choose the appropriate handler or boundary to log, preserving the correlation ID and root cause to avoid noise.

## 11. Seemingly Helpful Fixes That Reduce Reliability

**Catching `Exception` and returning a default "success".** This hides failures and corrupts state. Use fallbacks only when the substitute value is permitted by business rules and callers understand its meaning.

**Retrying every error indefinitely.** This increases load, masks bugs, and can duplicate side effects. Choose recoverable errors, retry budgets, and deduplication keys carefully.

**Making external HTTP calls inside long transactions.** While waiting on the network, the transaction can hold locks and connections, causing cascading impact. Separate external steps into explicit states and coordination workflows when needed.

**Checking conditions only in Java and trusting data stays valid.** Across multiple processes, invariants must be enforced at the shared data owner via atomic statements, locks, transactions, or database constraints.

**Assuming "send once" means "process once."** When connections drop after the receiver has processed a request, the sender may resend. Design idempotency for operations with side effects.

**Equating timeout with definite failure.** For payments or transfers, the outcome may be undetermined. Use a reconciliation state instead of automatically retrying as new.

**Synchronizing all data at all costs.** Not every update requires distributed transactions. Identify which data must be immediately consistent and which can converge eventually under explicit rules.

## 12. Risk-Based Decision Practice

When evaluating a business flow, follow this sequence:

1. **List side effects:** database writes, stock reservations, payments, events, notifications.
2. **Write down invariants:** what must never happen even if something fails mid-way.
3. **Mark boundaries:** which operations share a transaction; which dependencies are HTTP or message brokers; which components can slow down or go offline.
4. **Pick the minimal suitable safeguards:** validation, synchronization/atomic updates, transactions, timeouts, load limits, intermediate states, idempotency.
5. **Define recovery:** safe retries, reconciliation for unclear outcomes, compensation when an external step already committed.
6. **Test at failure points:** inject faults at each step and verify invariants, responses, logs, and resumability.

Not every small app needs circuit breakers, Sagas, or outbox tables. If updates live within a single database, transactions and clear invariants may solve most issues. When multiple external services are involved or events must stay consistent with data updates, heavier mechanisms can pay off. **The complexity of the mechanism must match the risk and impact of failure.**

### Applied questions

**Scenario A:** The order-creation API saves the order successfully, but the confirmation email fails. Business rules only require saving the order; the email can be sent later. Will you keep email in the synchronous flow or move it to a retryable mechanism? If moved, where is unsent work stored and how do you avoid unintended duplicate emails?

**Scenario B:** A user clicks "Pay" twice. The first attempt times out; the second returns success. Do you have definite proof the first did not charge? Which identifiers must be stored and transmitted to query, reconcile, and prevent double charging?

**Scenario C:** Two servers simultaneously read "1 item left," and both accept reservations. Why is `synchronized` on each server insufficient? Which conditional update or concurrency control would you use at the shared data store?

**Scenario D:** The recommendation service returns errors continuously. When can the recommendation block be hidden, when should requests to the dependency be limited, and which metrics show the fault is propagating to order placement?

For each scenario, outline the prior state, completed side effects, failure point, and acceptable post-failure state. Answers should rest on business invariants and risk evidence rather than picking a design pattern by habit.

## 13. Key Takeaways

To make source code reliable, understandable, and easy to change, clarify **what is allowed to fail**, **what must remain consistent**, and **how the system proceeds when outcomes are uncertain**.

- Prevent failure propagation with clear boundaries, timeouts, load limits, and safe graceful degradation.
- Keep state consistent with invariants, atomic operations, transactions, and valid state transitions.
- Use bounded retries and idempotency for operations that may be resent.
- Across multiple systems, design intermediate states, reconciliation, and safe replay; a single database transaction cannot cover all external side effects.
- Test failure points and contention cases, because "working when everything succeeds" is not enough to judge reliability.

Good design stops a small fault **right at its boundary** and leaves behind a state the system can explain, verify, and recover from.
