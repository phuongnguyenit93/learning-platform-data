# Avoiding Long-Running Transactions and Network Calls Inside Transactions

*Chapter: Transactions and Consistency*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at **Learning to organize software using layered architecture**. In a layered application, the application layer typically coordinates a use case and defines transaction boundaries; the business layer holds rules; and the data access layer performs reads and writes. A crucial design decision is keeping database transactions short enough to protect consistency without tying up resources while waiting on external work.

Long-running transactions commonly occur when a single method reads and updates data while also making HTTP calls to other services, sending synchronous messages, uploading files, or waiting for users. In such cases, database connections and locks can remain held for the entire wait duration. This lesson explains the harm caused, how to place transaction boundaries, and suitable coordination patterns when a use case spans multiple steps.

## 1. Transactions Should Protect a Data Unit of Work

A database transaction groups related read/write operations into an atomic unit consistent with the configured isolation level. If a step fails before commit, changes within the transaction can be rolled back. For example, when confirming an order, the application can update order status and record confirmation history inside the same transaction so the two changes cannot diverge.

In Spring, the boundary is typically placed on an application service method:

```java
@Service
public class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderHistoryRepository history;

    public ConfirmOrderService(
            OrderRepository orders,
            OrderHistoryRepository history) {
        this.orders = orders;
        this.history = history;
    }

    @Transactional
    public void execute(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        orders.save(order);
        history.recordConfirmed(order.id());
    }
}
```

Both storage operations belong to the same business unit. If recording history fails, the confirmed status must not commit on its own. This is where a transaction provides clear value.

Transactions should not wrap everything a use case performs. Calling a payment service, sending an email, fetching documents, or waiting on an identity service response are not database operations inside the same local transaction. Those tasks have different execution durations, failure modes, and retry semantics than a database.

## 2. Why Are Long-Running Transactions Harmful?

When a transaction stays open too long, multiple resources remain tied up unnecessarily:

- **Database connections:** a connection may be held from transaction start until commit/rollback. Pools have finite capacity; many requests waiting on the network simultaneously can exhaust the pool.
- **Locks:** update operations can hold row locks or other locks until the transaction ends. Other requests needing the same data must wait.
- **Data versions and storage resources:** long transactions can increase overhead for maintaining old snapshots or versions, depending on the database and isolation level.
- **Recoverability:** the longer a transaction runs, the more completed work must be rolled back if a final step fails.
- **Throughput:** requests holding connections and locks for long periods reduce the amount of work the database can process concurrently.

For example, a request holding a transaction for 8 seconds while waiting on a payment service may tie up a connection for nearly all 8 seconds, even though actual database work took only a few dozen milliseconds. As request volume grows, the connection pool rapidly becomes a bottleneck.

Long-running transactions also increase conflict likelihood. If an order remains locked while waiting on an external service, other operations trying to update that order may stall or fail with timeout/lock conflicts. Users perceive the system as slow even though the database is not running heavy queries.

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as Database
    participant P as Payment Service
    A->>DB: BEGIN + read/update order
    DB-->>A: Hold transaction/lock
    A->>P: Call payment
    Note over A,P: Wait on network, timeout, or retry
    P-->>A: Response after several seconds
    A->>DB: Write result + COMMIT
    Note over DB: Connection and lock held throughout wait
```

This diagram illustrates a common pitfall: the database must keep the transaction alive while the application is not even interacting with the database. If the external service is slow or unresponsive, resource hold time grows along with that wait.

## 3. Why Avoid Network Calls Inside @Transactional?

An HTTP call does not automatically join the application's database transaction. The `@Transactional` annotation normally manages transactions for the resource controlled by the corresponding transaction manager, such as a database via JDBC/JPA. If the payment service has already charged funds and the application's database transaction rolls back, the remote charge is not automatically reversed.

This creates two categories of risk:

1. **Holding database resources while waiting:** connections and locks may remain held even while no queries are running.
2. **Lack of cross-system atomicity:** the local database can roll back, but the remote service action has already happened and requires a separate compensation or reconciliation process.

Pattern to avoid:

```java
@Service
public class UnsafeCheckoutService {
    private final OrderRepository orders;
    private final PaymentClient paymentClient;

    public UnsafeCheckoutService(
            OrderRepository orders,
            PaymentClient paymentClient) {
        this.orders = orders;
        this.paymentClient = paymentClient;
    }

    @Transactional
    public void checkout(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        order.markPaymentPending();
        orders.save(order);

        // Do not hold a database transaction while waiting on HTTP.
        paymentClient.charge(order.paymentRequest());

        order.markPaid();
        orders.save(order);
    }
}
```

If the payment call takes 5 seconds, the transaction may hold the connection and locks for that entire time. If the payment service succeeds but the response is lost, the application may not know the outcome. If the application rolls back, local state fails to reflect that money was already charged.

Setting timeouts on HTTP clients is necessary, yet only bounds network wait time. It does not make a remote call an atomic part of a database transaction. Similarly, setting a transaction timeout can bound hung transactions, but does not replace proper boundary design.

## 4. Separating Use-Case Orchestration from Short Transactions

A useful structure lets an application service orchestrate multiple steps while dedicated beans execute each database unit in a short transaction. Network calls occur in between, once the previous transaction has committed and before the next begins.

For example, the first step prepares a payment attempt:

```java
@Service
public class PaymentPreparationService {
    private final OrderRepository orders;
    private final PaymentAttemptRepository attempts;

    public PaymentPreparationService(
            OrderRepository orders,
            PaymentAttemptRepository attempts) {
        this.orders = orders;
        this.attempts = attempts;
    }

    @Transactional
    public PaymentAttempt prepare(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        order.markPaymentPending();

        PaymentAttempt attempt =
                PaymentAttempt.createFor(order);

        orders.save(order);
        attempts.save(attempt);

        return attempt;
    }
}
```

This method only reads and writes required data, committing upon return. In this example, `PaymentAttempt` is treated as an immutable DTO holding the request and idempotency key needed for the external call, rather than a managed JPA entity or an object tied to a closed persistence context.

The orchestration step opens no transaction:

```java
@Service
public class CheckoutOrchestrator {
    private final PaymentPreparationService preparation;
    private final PaymentGateway paymentGateway;
    private final PaymentFinalizationService finalization;

    public CheckoutOrchestrator(
            PaymentPreparationService preparation,
            PaymentGateway paymentGateway,
            PaymentFinalizationService finalization) {
        this.preparation = preparation;
        this.paymentGateway = paymentGateway;
        this.finalization = finalization;
    }

    public CheckoutResult execute(OrderId orderId) {
        PaymentAttempt attempt = preparation.prepare(orderId);

        PaymentResult result;
        try {
            result = paymentGateway.charge(
                    attempt.request(),
                    attempt.idempotencyKey());
        } catch (PaymentTimeoutException exception) {
            finalization.markOutcomeUnknown(attempt.id());
            return CheckoutResult.pendingConfirmation();
        }

        return finalization.recordResult(attempt.id(), result);
    }
}
```

The final step records the result in a separate transaction:

```java
@Service
public class PaymentFinalizationService {
    private final PaymentAttemptRepository attempts;
    private final OrderRepository orders;

    public PaymentFinalizationService(
            PaymentAttemptRepository attempts,
            OrderRepository orders) {
        this.attempts = attempts;
        this.orders = orders;
    }

    @Transactional
    public CheckoutResult recordResult(
            PaymentAttemptId attemptId,
            PaymentResult result) {

        PaymentAttempt attempt = attempts.findById(attemptId)
                .orElseThrow(PaymentAttemptNotFoundException::new);

        Order order = orders.findById(attempt.orderId())
                .orElseThrow(OrderNotFoundException::new);

        if (result.isSuccessful()) {
            attempt.markSucceeded(result.providerReference());
            order.markPaid();
            attempts.save(attempt);
            orders.save(order);
            return CheckoutResult.paid(order.id());
        }

        attempt.markFailed(result.failureCode());
        order.markPaymentFailed();
        attempts.save(attempt);
        orders.save(order);
        return CheckoutResult.paymentFailed(order.id());
    }

    @Transactional
    public void markOutcomeUnknown(PaymentAttemptId attemptId) {
        attempts.findById(attemptId)
                .orElseThrow(PaymentAttemptNotFoundException::new)
                .markOutcomeUnknown();
    }
}
```

The types and methods in this example illustrate the structure; projects must define concrete statuses, results, and state transition rules. What must be preserved is that preparation and finalization are invoked through distinct Spring beans. Under default proxy configurations, internal calls from one method in the same object to another `@Transactional` method bypass the proxy, so annotations may not take effect as expected. Splitting transaction boundaries into separate beans or using explicit transaction management makes behavior predictable.

The network call in the example runs after `prepare` has finished its transaction. If the payment gateway times out, payment state is marked unknown for reconciliation rather than immediately concluding that payment failed.

## 5. A Timeout Does Not Mean Failure

When a client calls an external service and times out, at least three possibilities exist:

- The request never reached the service.
- The service received the request but has not finished processing.
- The service processed it successfully, but the response was delayed or lost.

Therefore, a timeout is an **indeterminate outcome**, not necessarily a failed operation. If the application resends a charge request with a new identifier, the customer could be charged twice.

Mechanisms for safe handling:

- **Idempotency key:** send a unique key per payment intent. When retrying the same intent, resend the same key so the provider recognizes duplicates.
- **Status lookup:** upon timeout, query the provider for the status of the transaction ID or idempotency key.
- **Intermediate states:** store `PENDING` or `UNKNOWN` to avoid confusing failures with unknown outcomes.
- **Reconciliation:** run a job inspecting transactions stuck in unknown states and update outcomes once evidence is obtained.
- **Bounded retries:** apply timeouts, backoff, and retry limits; never retry infinitely or generate new transaction IDs for the same intent.

Retrying must follow the remote service's contract. Not every endpoint is idempotent. If a provider does not support idempotency, the application needs a lookup workflow or manual handling tailored to the business risk.

## 6. Using Transactional Outbox for Reliable Event Publishing

Another issue arises when an application updates the database and needs to publish a message. If the database commits first and the process crashes before publishing, the event is lost. If the message is published first and the database rolls back, consumers receive an event for an uncommitted change.

Transactional Outbox solves this gap by writing business data and an outbox record inside the same database transaction:

```mermaid
flowchart TD
    A["Application Service"] --> B["Single database transaction"]
    B --> C["Update Order"]
    B --> D["Write Outbox Event"]
    C --> E["COMMIT"]
    D --> E
    E --> F["Outbox Publisher"]
    F --> G["Message Broker"]
    G --> H["Consumer processes"]
```

Once the transaction commits, both the business change and the outbox record exist. An independent publisher reads unsent records and publishes messages afterward. The publisher marks them sent via a separate database operation.

Accept that the publisher may publish a message successfully and crash before marking it sent. Upon restart, it may publish the message again. Consumers should therefore handle duplicates safely, typically by storing processed `eventId` values inside the same transaction as consumer data updates. Outbox provides reliable at-least-once messaging; it does not guarantee exactly-once delivery across all components.

Example structure:

```java
@Transactional
public void requestPayment(Order order) {
    order.markPaymentPending();
    orders.save(order);

    outbox.save(OutboxEvent.paymentRequested(
            UUID.randomUUID(),
            order.id(),
            order.total()
    ));
}
```

The publisher reads the outbox after this transaction commits and only then calls the message broker. If an HTTP call to a provider is needed, a worker can read the event, commit claiming the job, make the network call outside any transaction, and persist the outcome in a new transaction. Never keep a database transaction open while waiting on a broker or HTTP call.

Outbox fits when event publishing must stay consistent with database changes. For non-critical notifications, a post-commit best-effort mechanism may suffice, understanding that the process can crash between commit and dispatch.

## 7. When Processes Span Multiple Systems: Sagas and Compensating Actions

A local database transaction cannot automatically roll back an operation completed in another system. When a process spans multiple services, a Saga may be needed: split the workflow into local steps where each step commits independently; if a later step fails, the system executes defined compensating actions.

Example checkout workflow:

1. Create order in awaiting-payment status.
2. Request payment service to collect funds.
3. Confirm inventory reservation.
4. Transition order to confirmed status.

If inventory reservation fails after payment was collected, the workflow can request a refund. A refund is a business-level compensating action, not a database rollback of the payment service.

Sagas can be centrally coordinated (orchestration) or react to events across services (choreography). Both approaches require:

- Durably persisted workflow progress state.
- Timeouts and retry policies for every step.
- Side-effecting operations protected by idempotency.
- Compensating actions defined in business terms.
- Handling for when compensation itself fails or requires human intervention.

Do not introduce Sagas into a workflow involving only a few local database operations. They add states and operational complexity; use them only when work genuinely crosses independent boundaries and requires long-lived progression.

## 8. Handling Batch and Long-Running Work with Chunked Transactions

An import job processing hundreds of thousands of records should not hold a single transaction from start to finish unless there is a special atomicity requirement. Large transactions hold many locks, generate large rollback segments, and strain database memory or logs.

A common approach splits work into chunks:

- Read a bounded batch of data.
- Validate and transform data outside transactions when locking is unnecessary.
- Write one batch inside a short transaction.
- Commit and save a checkpoint recording progress.
- Proceed to the next batch.

If the job stops partway through, it can resume from the checkpoint. To prevent duplicate writes, lock source identifiers, use unique constraints, or apply per-record idempotent handling. If business rules strictly require the entire batch to be atomic, weigh the costs and limits of large transactions, or consider staging data first and switching state in one controlled step.

For tasks taking minutes, never open a transaction and wait for file uploads, user confirmations, or external services to complete. Persist progress state and process via recoverable steps.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Adding `@Transactional` makes everything in the method atomic | The annotation manages transactions for the configured resource; external HTTP or messages do not automatically join |
| Setting a timeout solves long transactions | Timeouts bound wait duration, yet connections/locks may still be held until expiration |
| If HTTP times out, the remote operation never happened | The service may have processed it and lost the response; unknown states and reconciliation are needed |
| Using `REQUIRES_NEW` eliminates all issues | The outer transaction may still hold resources; the new transaction increases connection demand |
| Sending events after commit is always reliable | The process can stop after commit and before sending; Outbox closes this gap |
| Splitting transactions always preserves overall workflow atomicity | Each chunk commits independently; checkpoints, idempotency, and partial-failure handling are needed |

In particular, `REQUIRES_NEW` is not a default fix for long network calls. It creates an independent transaction for the invoked part, while the outer transaction may remain open holding connections or locks. Choose propagation based on concrete consistency requirements, not merely to make code run.

## 10. Designing and Verifying Transaction Boundaries

When designing a use case, follow this sequence:

1. Identify which database changes must commit or roll back together.
2. Group those changes into a local transaction in the application layer or another suitable boundary.
3. End the transaction before calling HTTP endpoints, message brokers, email, file storage, or waiting on users.
4. Persist intermediate state if the workflow must resume after an external call.
5. Use idempotency keys, bounded retries, timeouts, and reconciliation for side-effecting calls.
6. Use an Outbox when event emission must stay consistent with database commits.
7. Use a Saga when multi-step workflows across systems require compensating actions.
8. For batches, process in chunks and store checkpoints if partial commits are permitted.

Validate the design with these questions:

- While a request waits on the network, is any database transaction still open?
- Are any connections or locks held simply because another service responds slowly?
- If the process stops after the external service succeeds but before updating the database, how does the system recover?
- If a timeout occurs, does the application distinguish confirmed failure from indeterminate outcome?
- Can retries cause duplicate side effects?
- Are there tests verifying transaction rollback when local persistence fails?
- Are metrics for transaction duration, connection pool usage, lock waits, and timeouts tracked to spot production issues?

In Spring, inspect actual transaction behavior via transaction logs, tracing, or connection pool metrics rather than relying solely on annotations. Remember `@Transactional` is typically proxy-based; self-invocation within the same bean can bypass the proxy. Placing boundaries on public methods of beans called externally makes behavior clearer. Also configure separate timeouts for HTTP clients and transaction managers aligned with operational goals.

Short transactions do not mean every use case is allowed only one transaction. A workflow can comprise multiple local transactions interspersed with network calls and recovery steps. What is essential is explicitly tracking state at each step, accepting that partial work may complete, and providing proper continuation or compensation mechanisms. Organizing code this way holds database resources only as long as necessary and keeps the application resilient when external systems slow down or fail.
