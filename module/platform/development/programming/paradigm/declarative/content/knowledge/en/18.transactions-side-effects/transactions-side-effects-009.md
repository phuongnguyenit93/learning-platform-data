# Timeouts, Cancellation, and Limits on Undoing Side Effects

An operation in a system often has to wait for another resource or service: acquiring a database connection, calling a payment API, reading a message from a queue, or waiting for a background task to finish. Without a wait limit, a hung request can hold threads, connections, and memory indefinitely. When the caller loses patience and cancels the request, backend work does not necessarily stop either.

Three concepts must be distinguished:

- **Timeout:** a limit on how long an operation is allowed to wait or finish under contract.
- **Cancellation:** requesting an in-flight task to stop.
- **Rollback/compensation:** handling changes that already happened to restore or move the system into an acceptable business state.

A timeout does not automatically halt all work. Cancellation does not guarantee the task stopped immediately. Rollback takes effect only within the scope controlled by the transaction mechanism; an already-sent email or a payment accepted by an external gateway cannot vanish simply because a database transaction rolled back.

In declarative programming, we describe time limits, cancellation conditions, and desired consistency contracts. The runtime, executor, HTTP client, database, or transaction manager executes corresponding mechanisms. Designers must still define boundaries and how to handle cases where a step has already produced side effects.

## 1. Timeouts, deadlines, and cancellation

These related concepts solve different problems.

| Concept | Meaning | Example |
|---|---|---|
| Timeout | Maximum duration for one operation or wait | Wait for a database connection at most 2 seconds |
| Deadline | Final timestamp by which the entire request remains valid | Request must finish before timestamp T |
| Cancellation | Asking an executing task to stop | User leaves the page and cancels report export |
| Rollback | Undoing changes within a transaction | Database discards uncommitted updates |
| Compensation | Performing a compensating business action | Issuing a refund transaction after collecting payment |

Timeout typically applies to an individual operation. Deadline bounds total duration of an entire flow, including sequential calls. Cancellation is a signal requesting termination; whether it succeeds depends on whether the task supports cancellation.

### 1.1. Per-step timeout vs. request-wide deadline

Suppose a request must:

1. Read user profile.
2. Fetch product list.
3. Call pricing service.
4. Persist result.

If each step has a 3-second timeout, total duration can far exceed 3 seconds. A 5-second deadline for the whole request means later steps must use remaining time rather than each step starting a fresh 3-second budget.

~~~text
Total deadline: 5 seconds

Read profile    0.4s
Fetch products  1.1s
Pricing         2.0s
Save result     0.8s
-----------------------
Total           4.3s
Remaining       0.7s
~~~

If pricing nearly exhausts the budget, saving the result must receive the remaining timeout or not start at all. This keeps the system from continuing work whose output is no longer useful to the caller.

## 2. Why are time limits needed?

Timeouts are part of resource management and system stability:

- Avoid threads waiting indefinitely when a dependency hangs.
- Avoid holding connection pools for too long.
- Bound pending work in queues.
- Make request response times more predictable.
- Prevent failures in one service from cascading to callers.
- Enable controlled retries or appropriate error responses.

Omitting a timeout does not mean the operation will finish. It can wait forever, retain resources, and starve other requests.

### 2.1. Timeout is not exact execution duration

A 2-second timeout is usually the threshold where an API starts reporting expiration. It is not a guarantee that every thread stops at millisecond 2,000. Schedulers, network latency, exception handling time, and cancellation responsiveness all affect actual timing.

Treat timeouts as operational bounds, not real-time precision clocks.

## 3. Placing timeouts at the right boundaries

A request may traverse multiple layers. Each layer must know which kind of wait it bounds.

| Boundary | Example limit |
|---|---|
| Request ingress | Max processing time at gateway or server |
| Connection acquisition | Connection pool wait timeout |
| Lock waiting | Max wait time to acquire a lock |
| Network read/write | Connect timeout, read/request timeout |
| Database query | Query timeout or statement timeout |
| Queue | Message wait timeout or processing time |
| Background task | Deadline and cancellation policy |

Setting a timeout at one layer does not automatically constrain all underlying layers. For instance, an HTTP server stopping its wait for a response does not mean a database query or background task stopped.

### 3.1. Combining timeouts with resource limits

Timeouts should accompany capacity limits on pending work:

- Connection pools bound connection counts and acquisition wait time.
- Thread pools bound thread counts and queue sizes.
- Queues bound capacity or message retention time.
- APIs bound concurrent requests and payload sizes.

If you set timeouts while allowing pending work queues to grow unboundedly, the system can still exhaust memory or accumulate hordes of tasks awaiting cancellation.

## 4. Cancellation is usually cooperative

In many runtimes, a cancel request does not forcibly kill running instructions. Work must inspect a cancellation signal or call APIs responsive to cancellation.

A loop can stop at a safe checkpoint:

~~~java
import java.util.concurrent.CancellationException;

for (Item item : items) {
    if (Thread.currentThread().isInterrupted()) {
        throw new CancellationException("Task cancelled");
    }

    process(item);
}
~~~

The thread is flagged interrupted, and the loop checks that flag before processing the next element.

Cooperative cancellation helps work:

- Stop at safe boundaries.
- Close owned resources.
- Finalize or discard temporary state.
- Avoid leaving half-built data structures.
- Return clear outcomes or cancellation statuses.

If code ignores cancellation signals and keeps running, callers may already receive timeout errors while the task continues consuming resources.

## 5. Interruption in Java

Java uses an interrupt flag to notify a thread of an interruption request. It is a cooperative signal, not a thread-kill command.

Waiting methods such as `Thread.sleep`, `Object.wait`, and `BlockingQueue.take` can throw `InterruptedException` when interrupted. When this exception is thrown, the interrupt flag is normally cleared.

### 5.1. Propagating `InterruptedException` to callers

If the method signature allows, the cleanest option is propagating the exception:

~~~java
void processBatch() throws InterruptedException {
    for (Item item : items) {
        Thread.sleep(100);
        process(item);
    }
}
~~~

The caller can decide to stop, clean up, or transition job status. Preserving `InterruptedException` prevents losing the cancellation signal.

### 5.2. Restoring the interrupt flag when you cannot propagate

If you must catch `InterruptedException` without declaring `throws`, restore the interrupt flag after cleanup:

~~~java
void refreshCache() {
    try {
        Thread.sleep(500);
        loadCache();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return;
    }
}
~~~

Never catch and swallow the exception silently. When the interrupt flag is cleared without restoration, upper callers may never realize the task received a cancellation request.

### 5.3. Cleanup on interruption

Resources must close even when work is canceled:

~~~java
import java.io.IOException;
import java.io.InputStream;

void consume() throws InterruptedException, IOException {
    try (InputStream input = openInput()) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }

            int value = input.read();
            if (value == -1) {
                break;
            }

            process(value);
        }
    }
}
~~~

`try-with-resources` closes `InputStream` when the loop finishes normally or exits via exception. For other resources, use equivalent cleanup mechanisms.

Checking interruption at the top of the loop detects cancellation only between reads. An ordinary `InputStream` does not necessarily wake a blocked `read()` upon thread interruption; for long-blocking I/O, use API timeouts, interruptible channels, or explicit resource closure from cancellation handlers.

## 6. Timeouts when waiting on `Future`

`ExecutorService` allows submitting background tasks and obtaining a `Future`. Callers can await results with a time limit:

~~~java
import java.util.concurrent.*;

void run() throws InterruptedException, ExecutionException {
    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        Future<Result> future = executor.submit(this::calculate);

        try {
            Result result = future.get(2, TimeUnit.SECONDS);
            use(result);
        } catch (TimeoutException ex) {
            future.cancel(true);
            reportTimeout();
        }
    } finally {
        executor.shutdown();
    }
}
~~~

`Future.get` with a timeout caps how long the caller waits. On expiration, `get` throws `TimeoutException`. Calling `cancel(true)` requests task cancellation and lets the executor interrupt the running thread if possible.

This example assumes a class providing `calculate()`, `use()`, and `reportTimeout()`; required `java.util.concurrent` imports appear at the top. In server applications, executors are usually long-lived at the application level rather than created per request.

### 6.1. `cancel(true)` does not guarantee the task has stopped

If a task is inside code that ignores interrupts or calls non-interruptible libraries, it may keep running. `cancel(true)` is a cancellation request; task code and called APIs must cooperate.

After `cancel`, the `Future` may report cancelled while underlying work has not fully stopped. Do not treat `Future` status as proof that all side effects ceased.

### 6.2. Managing `ExecutorService`

`ExecutorService` is a managed resource. `shutdown` stops accepting new tasks and lets already-submitted tasks finish. `shutdownNow` attempts to stop running tasks via interrupts and returns unstarted tasks, yet still does not guarantee immediate termination of running tasks.

In server applications, executors usually have application-level lifecycles; never create and shut down an executor per request. Configure thread counts, queues, thread names, and rejection policies appropriately.

## 7. `CompletableFuture` and timeouts

`CompletableFuture` provides methods to bound completion time of a future.

### 7.1. `orTimeout`

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> future = startAsyncCalculation();

future.orTimeout(2, TimeUnit.SECONDS)
    .thenAccept(this::use)
    .exceptionally(error -> {
        handleFailure(error);
        return null;
    });
~~~

`orTimeout` completes the `CompletableFuture` exceptionally with `TimeoutException` if not completed within the specified duration. It updates the future's completion state.

That does not mean the original background task stopped. If the task is still running in an executor or calling external services, it can continue producing side effects.

### 7.2. `completeOnTimeout`

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> future = startAsyncCalculation();

future.completeOnTimeout(fallbackResult, 2, TimeUnit.SECONDS)
    .thenAccept(this::use);
~~~

`completeOnTimeout` completes the future with a fallback value on timeout. This helps when a valid fallback exists, yet does not stop the underlying calculation.

Fallbacks must represent an acceptable business outcome. Never use fabricated defaults to mask errors when callers need to know real data could not be produced.

`orTimeout` and `completeOnTimeout` were introduced in Java 9. On Java 8, coordinate timeouts manually via executors or libraries.

### 7.3. `cancel` on `CompletableFuture`

`CompletableFuture` supports `cancel` and completes the future in a cancelled state. However, `CompletableFuture` does not directly own or control every background task producing its value. Canceling the future does not guarantee underlying threads or I/O operations stop.

When true cancellation is needed, retain a handle to the underlying execution mechanism—such as an executor `Future`, HTTP request handle, or dedicated cancellation token—and coordinate cancellation through its API.

## 8. Timeouts and cancellation in HTTP clients

Java's `HttpClient` (since Java 11) supports per-request timeouts:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

void fetch() throws IOException {
    HttpClient client = HttpClient.newHttpClient();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://service.example.test/orders"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

    try {
        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        handle(response);
    } catch (HttpTimeoutException ex) {
        handleTimeout();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        handleCancellation();
    }
}
~~~

Request timeout caps response wait time per `HttpClient`'s contract. If the thread is interrupted while `send` waits, it can throw `InterruptedException`. The example sits inside a method declaring `throws IOException`; helper `handle*` implementations are omitted.

### 8.1. Asynchronous calls

~~~java
CompletableFuture<HttpResponse<String>> requestFuture =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

requestFuture.whenComplete((response, error) -> {
    if (error != null) {
        handleFailure(error);
    } else {
        handle(response);
    }
});
~~~

Callers can retain `requestFuture` to track or request cancellation. HTTP request cancellation is best effort; effectiveness depends on timing and client capabilities. Even when the client stops waiting, the server may have received and processed the request.

### 8.2. Client timeout is not server rollback

Suppose a client sends an order creation command, the server writes and commits the order, and the response is delayed. The client times out and cancels the request. The server does not automatically delete the committed order.

If the client retries immediately, it may create a duplicate order. Hence, side-effecting operations need idempotency keys or status lookup mechanisms before retrying.

## 9. Timeouts with databases

JDBC allows setting query timeouts on a `Statement`:

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(
             "select * from orders where customer_id = ?")) {
    statement.setLong(1, customerId);
    statement.setQueryTimeout(3);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            readOrder(rows);
        }
    }
}
~~~

`setQueryTimeout` sets a limit in seconds for statement execution per the JDBC contract. Drivers and databases vary in how they cancel queries and when errors surface. Verify behavior on the actual driver and database.

### 9.1. Query timeout vs. transaction timeout

Query timeout bounds a single statement. Transaction timeout bounds the duration of the transaction scope per the transaction manager or framework. These two limits are not synonymous.

A transaction can contain multiple statements, each with its own timeout. Conversely, transaction expiration does not guarantee an active external I/O call stops immediately.

### 9.2. Expiration does not prove data rolled back

If the database cancels a statement, transaction state depends on the database, driver, and failure point. The transaction may stay active, become rollback-only, or roll back depending on context.

Applications must handle exceptions, close resources, and let the transaction manager or transaction code terminate properly. Never catch a timeout exception and continue committing a transaction in an unclear state.

## 10. Transactions and limits of rollback

Database transactions typically provide ACID properties within resources managed by the transaction manager:

- Atomicity: changes in the transaction commit together or roll back per database mechanics.
- Consistency: data constraints hold when the transaction succeeds.
- Isolation: concurrent transactions are isolated per selected isolation level.
- Durability: committed changes persist per storage system guarantees.

Example:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

UPDATE accounts
SET balance = balance + 100
WHERE id = 20;

COMMIT;
~~~

If an operation fails before commit and the transaction rolls back, the database discards both uncommitted changes. Yet that applies only to changes within that transaction.

### 10.1. Rollback does not reverse all side effects

Suppose within the same flow:

1. Write order to database.
2. Call external payment API.
3. Send confirmation email.
4. A later step fails.

Database rollback can undo uncommitted order changes. It cannot automatically:

- Recall already-sent emails.
- Delete requests already accepted by a payment provider.
- Undo messages already processed by another consumer.
- Reclaim files already downloaded by users.
- Undo changes in another system outside the same transaction.

This is the critical boundary between local transactions and distributed side effects.

### 10.2. Spring `@Transactional` does not create a system-wide transaction

In Spring applications, `@Transactional` usually instructs the transaction manager to manage transaction scope across one or more integrated resources. For local database transactions, rollback governs only changes inside that transaction.

Spring's common default rolls back on `RuntimeException` or `Error` exiting the transactional method; checked exceptions do not auto-trigger rollback by default. `rollbackFor` or other rollback rules can be configured when required by business logic.

Never infer that placing `@Transactional` on a method will automatically roll back HTTP requests, emails, files, or external service calls. Distributed transactions require dedicated coordination mechanisms, and not every system supports or should use them.

## 11. Compensation: compensating actions

When side effects occurred outside a local transaction, the system may need a compensating business action.

Order placement flow example:

1. Reserve warehouse stock.
2. Charge via payment provider.
3. Confirm order.
4. Send notification.

If order confirmation fails after charging, the system can send a refund request and release reserved stock.

Compensation is not a physical rollback. It is a new action designed to bring business state back to an acceptable state.

### 11.1. Compensation is not always a perfect inverse

- Sent emails cannot be recalled; a correction email may be sent.
- Collected funds may need refunding, though fees or settlement delays can differ.
- Dispatched goods cannot automatically return to inventory; a returns workflow is needed.
- Messages processed by consumers may require compensating messages.

Thus, compensation must be designed as an independent business step with its own state, retries, and monitoring.

## 12. Sagas for multi-service workflows

A Saga splits a long process into multiple local transactions. Each successful step can have a matching compensating action if a later step fails.

~~~text
T1: Reserve stock ---------> C1: Release stock
       |
       v
T2: Charge payment --------> C2: Refund payment
       |
       v
T3: Create shipment -------> C3: Cancel shipment
       |
       v
T4: Complete order
~~~

If T3 fails after T1 and T2 succeed, Saga coordination can execute C2 and then C1 per defined policy. C3 need not run if the shipment was never created.

Sagas typically organize in two ways:

- Orchestration: a coordinator decides next steps and compensations.
- Choreography: services emit events and react to events.

Sagas do not provide isolation and atomicity like a single database transaction. While a workflow runs, services can observe intermediate states. Systems must model pending states, retries, timeouts, compensation, and duplicate event handling.

## 13. Idempotency under timeouts and retries

A request may already have been processed by the server even when the client receives no response. If the client resends, the server must distinguish a retry of the previous operation from a new operation.

Idempotency ensures repeating the same request under the same key produces no extra side effects beyond the first valid execution's result.

Example payment API accepting an idempotency key:

~~~http
POST /payments
Idempotency-Key: order-8472-payment
Content-Type: application/json
~~~

The server stores the key with processing status and result. When receiving an existing key again, the server returns the prior outcome or in-progress status per API contract rather than creating a new charge.

### 13.1. Idempotency must be guarded by atomic storage

A naive implementation that checks a key and then saves the outcome can hit a race condition:

1. Request A checks that key does not exist.
2. Request B also checks that key does not exist.
3. Both execute the payment.

Therefore, claiming key ownership must be guarded by a unique constraint, transaction, or atomic operation. Idempotency records typically store:

- Key and scope, such as tenant or operation.
- Payload hash to detect key reuse with differing content.
- Status: processing, succeeded, or failed.
- Reference ID to the external side effect.
- Replayable response for retries.

Never use the same idempotency key for two different business operations.

### 13.2. Retries must be bounded

Retries help overcome transient network issues, yet unbounded retries increase load and can amplify incidents.

A retry policy must define:

- Which errors are retryable.
- Maximum attempt count.
- Progressive backoff and jitter.
- Remaining total deadline.
- Idempotency or deduplication mechanisms.
- When to transition to failed or manual-intervention states.

Never retry every error. Validation, authorization, or malformed request errors rarely resolve on resend.

## 14. Deadline propagation across services

When service A calls B, and B calls C, each service should know the remaining time of the original request.

~~~text
Client
  |
  | 5s deadline remaining
  v
Service A
  |
  | 3.8s remaining
  v
Service B
  |
  | 2.1s remaining
  v
Service C
~~~

If each service sets a fresh 5-second timeout, total elapsed time can far exceed the client's limit. Instead, propagate deadlines or remaining time budgets.

### 14.1. Use monotonic clocks for elapsed time

Inside a Java process, `System.nanoTime` suits measuring elapsed durations because it is unaffected by system wall-clock adjustments.

~~~java
long start = System.nanoTime();
long budgetNanos = Duration.ofSeconds(5).toNanos();

long elapsed = System.nanoTime() - start;
long remainingNanos = budgetNanos - elapsed;

if (remainingNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

Avoid `System.currentTimeMillis` for measuring durations when system clocks can sync or jump mid-processing.

### 14.2. Propagating deadlines over the network

`System.nanoTime` has meaning only inside a single process and cannot be sent directly to another service. Across networks, send either an absolute deadline or remaining time.

When sending absolute timestamps, account for clock skew across hosts. When sending remaining time, each hop must subtract consumed time before calling downstream and must never reset the original budget.

In both approaches, each service should reserve a margin for cleanup, logging, and returning responses rather than spending 100% of remaining time on the final dependency call.

## 15. Cleanup and states upon cancellation

Cancellation can happen at multiple points:

- Before work begins.
- While waiting for a resource.
- During computation.
- While sending an outbound request.
- After a side effect was accepted.
- After commit but before the caller receives the response.

Each point needs a suitable policy. Examples:

| Cancellation point | Potentially appropriate handling |
|---|---|
| Not yet started | Remove from queue if possible |
| Waiting for lock | Stop waiting and release waiter |
| Computing | Check interrupt or cancellation token |
| Making HTTP call | Request client cancellation; verify server state if needed |
| Database already committed | Cannot roll back committed transaction; compensate if business requires |
| Message already sent | Consumer handles idempotently or receives compensating message |

Cleanup belongs in `finally` blocks or auto-closing resource mechanisms. Never assume the caller reliably receives the final response.

## 16. Outbox pattern for transaction-originated side effects

A common issue is updating the database and then sending a message. If the database commits and message sending fails, business state and messaging state diverge.

The Outbox pattern solves this by writing business changes and an outbox row within the same database transaction:

~~~text
Database transaction
  |
  +--> Update order
  |
  +--> Insert outbox event
  |
  +--> COMMIT
          |
          v
   Outbox publisher
          |
          v
       Message broker
          |
          v
       Consumer
~~~

The publisher reads the outbox and sends messages. If sending fails, it retries. If sending succeeds and the publisher crashes before marking sent, the message can be resent; consumers must be idempotent or deduplicate.

Outbox does not enlist the message broker in the database transaction. It guarantees business updates and event-publishing intent persist together, then delivers messages via an observable retry mechanism.

## 17. Designing APIs for timeouts and cancellation

APIs should distinguish these states:

- Request received.
- Processing.
- Completed.
- Deadline exceeded.
- Cancellation requested.
- Successfully canceled.
- Cannot cancel because side effects already occurred or work finished.
- Outcome unknown, requiring status lookup.

For long-running tasks, rather than holding an HTTP request open until completion:

1. Accept the request and return an operation ID.
2. Process in the background.
3. Let clients query status.
4. Provide a cancellation request endpoint.
5. Return final status and result or error.

Cancellation endpoints should state clearly whether they merely recorded a cancellation request or confirmed work stopped. If work already committed, status may become completed even though the client just sent a cancellation request.

## 18. Testing timeouts, cancellation, and compensation

Tests must do more than verify a timeout exception was thrown. Verify what states tasks, resources, and side effects end up in afterward.

### 18.1. Testing timeouts

- Use slow fakes or stubs to verify callers time out per contract.
- Verify single-step timeouts do not exceed request-wide deadlines.
- Test wait limits on connection pools, locks, HTTP, and queries.
- Avoid long sleeps and flaky wall-clock tests when controllable clocks or schedulers can be injected.

### 18.2. Testing cancellation

- Verify tasks receive interrupt or cancellation signals.
- Verify loops exit at safe checkpoints.
- Verify resources close cleanly.
- Verify executors do not leak abandoned tasks.
- Test scenarios where underlying libraries ignore interrupts.

### 18.3. Testing transaction boundaries

- When errors occur before commit, verify database changes roll back.
- When commit succeeds but responses drop, verify retries create no duplicate records or charges.
- When HTTP calls or emails already executed, verify database rollback is not mistaken for undoing those side effects.

### 18.4. Testing Sagas and compensation

- Simulate failure at every Saga step.
- Verify the right compensations execute in the right order.
- Verify compensations are retryable and idempotent.
- Verify compensation failures and transitions to intervention states.
- Test duplicate or out-of-order messages.

### 18.5. Testing deadline propagation

Build a simulated chain of delayed services. Verify each hop receives remaining budget, never resets original timeouts, and halts when the deadline expires.

## 19. Common design mistakes

**Setting client timeouts and assuming the server stopped.** The server may continue running and commit after the client gives up.

**Treating `Future` timeouts as cancellation.** The `Future` may complete exceptionally while the underlying task keeps running.

**Catching and ignoring `InterruptedException`.** The cancellation signal is lost and work continues.

**Retrying non-idempotent operations.** A timed-out request may have caused side effects; retries can create duplicate transactions.

**Rolling back a database expecting emails or HTTP requests to vanish.** External side effects are not locally rolled back.

**Setting independent timeouts per hop without an overall deadline.** Total elapsed time can far exceed the original request SLA.

**Skipping cleanup on cancellation.** Connections, file handles, locks, or permits can leak.

**Treating compensation as exact rollback.** Compensating actions can fail, lag, or only restore business-equivalent state.

**Unbounded retries.** Systems can amplify failures and exhaust resources.

**Not persisting state for long-running tasks.** After timeouts or dropped connections, clients cannot tell whether work finished, is running, or was canceled.

## 20. Process for designing timeouts and side effects

A practical process:

1. List steps waiting on resources, I/O, and external services.
2. Set individual timeouts on each boundary that can hang.
3. Define overall deadlines and how remaining time propagates.
4. Identify which APIs or code paths respond to cancellation.
5. Choose safe checkpoints for interrupt checks and cleanup.
6. Identify which transactions protect database changes.
7. List side effects outside transactions.
8. Add idempotency for operations that may retry.
9. Design compensation or Sagas when business reversal is needed.
10. Use outbox when events must align with database commits.
11. Persist statuses and results so callers can look them up.
12. Test timeouts, cancellation, rollbacks, retries, and compensation separately.

## 21. Viewing through a declarative programming lens

A processing contract can specify:

- Requests must complete within a deadline.
- Each dependency call has a maximum timeout.
- Tasks must respond to cancellation at safe points.
- Resources must be released upon completion or cancellation.
- Database updates must belong to appropriate transactions.
- External side effects must support idempotency or compensation.
- Final outcomes must be observable and queryable.

Runtimes and frameworks execute corresponding mechanisms: executors manage tasks, interrupts carry cancel signals, HTTP clients bound waits, databases manage transactions, and application workflows coordinate retries or compensation.

Declaring a timeout does not make side effects disappear. Design must state explicitly what is protected by transactions, what can only be requested to cancel, and what must be compensated via a new business action.

## 22. Conclusion

Timeouts limit wait duration; deadlines limit total workflow duration; cancellation asks work to stop; rollback undoes uncommitted changes inside a transaction; compensation creates a new action to restore business state after side effects have occurred.

In Java, interrupts and `Future` cancellation are generally cooperative mechanisms. `CompletableFuture` timeouts do not automatically stop background work. HTTP clients may stop waiting while servers continue processing requests. Database transactions cannot automatically recall emails, messages, or payments accepted by external systems. Building reliable systems requires propagating deadlines, cleaning up properly, making retries idempotent, designing compensation or Sagas when needed, and testing each side-effect boundary individually.
