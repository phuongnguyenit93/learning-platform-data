# Testing Request Cancellation Before Work Completes

> **Chapter:** Errors and Resilience  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learn how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

A user submits a report-generation request that takes 40 seconds, then closes the browser tab after 3 seconds. A reverse proxy drops the connection due to a timeout. Or an HTTP client hits its deadline right after the server already sent a payment request to an external provider. In all three cases, the caller **is no longer waiting for the result**, yet that **does not prove server-side work stopped, the database rolled back, or external side effects never occurred**.

That is why **testing request cancellation before work completes** is an integration test about *boundaries*, not merely exception handling: HTTP connections, threads or reactive subscriptions, executor tasks, PostgreSQL transactions, outbound HTTP calls, messages/outbox rows, and open handles all have distinct lifecycles. Simply calling `future.cancel(true)` and asserting `isCancelled()` checks only a JVM handle—not whether computation stopped, connections returned to the pool, or side effects committed.

This lesson uses a **shipping quote calculation** service for illustration: an HTTP API accepts a request, calls an external pricing service, writes to PostgreSQL, and optionally emits an event via an outbox. Test scenarios separate **cancellation before commit**, **cancellation after commit**, **disconnect while streaming responses**, **downstream deadlines**, **background task cancellation**, and **restarts while incomplete**. The goal is a system with verified, well-defined behavior—without promising that every client disconnect is detected instantaneously by the server.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish client disconnects, HTTP timeouts, explicit cancellation, `Future.cancel`, reactive cancellation, and cancelling a long-running business operation.
2. Draw the timeline from request receipt to DB commit, outbox publish, and response delivery, identifying the **point of no return**.
3. Choose **best-effort abort**, **cooperative cancellation**, **durable cancel request**, or **let work finish** based on business semantics.
4. Propagate deadlines/cancellation signals across layers without assuming a closed HTTP socket rolls back every transaction.
5. Explain `Thread.interrupt`, `Future.cancel(true)`, `CompletableFuture.cancel`, `DeferredResult`, `StreamingResponseBody`, and Reactor `CANCEL` within their real scopes.
6. Design PostgreSQL transactions so requests cancelled **before commit** leave no business rows, and committed requests are not treated as never having happened.
7. Verify timeouts, retries, idempotency keys, and `UNKNOWN` states when outbound HTTP calls may already have been processed by the provider.
8. Build deterministic JUnit 5/Spring TestContext/PostgreSQL Testcontainers tests using latches and fault injection instead of `Thread.sleep`.
9. Test real HTTP cancellation over `RANDOM_PORT`, closing response streams, handling I/O cancellation, and releasing connections/threads.
10. Separate Reactor/`StepVerifier.thenCancel()`, Kafka/outbox, S3 multipart, and task executor tests according to the evidence they genuinely produce.
11. Evaluate HTTP status, DB state, open resources, in-flight tasks, metrics, and residual risks after cancellation.

## 1. End-to-End Problem and Execution Boundaries

Consider this API:

```http
POST /api/quotes
Idempotency-Key: quote-command-7d4a
Content-Type: application/json

{"orderId":"56d552fa-b9c8-4b54-8424-4ecdbd0c7736","destination":"HCM"}
```

Processing path:

```mermaid
flowchart LR
    C["Client / reverse proxy"] --> A["Spring Boot API"]
    A --> S["Quote service / deadline"]
    S --> H["External pricing HTTP"]
    S --> DB[("PostgreSQL: quotes + outbox")]
    DB --> P["Outbox publisher"]
    P --> K[("Kafka")]
    A --> R["HTTP response"]
```

There are at least **six milestones**:

| Milestone | Event | What Is Proven | What Is Not Yet Proven |
|---|---|---|---|
| T0 | HTTP request arrives | Server can begin processing | No side effect has definitely occurred |
| T1 | Service starts pricing call | Outbound attempt initiated | Did the provider receive and process it? |
| T2 | Provider returns valid price | Data available to compute quote | Has the local DB committed? |
| T3 | Transaction INSERT quote + outbox | SQL executed inside transaction | Transaction can still roll back |
| T4 | PostgreSQL COMMIT succeeds | Quote/outbox durably persisted per DB contract | Did client get the response or Kafka get the event? |
| T5 | HTTP 201 response sent by server | Server wrote to response transport | Did the client finish reading or save the result? |

The user may drop the connection **between any two milestones**. Closing before T4 *may* lead to rollback if the app detects the cancellation signal in time and enforces that policy. Closing after T4 **cannot** turn a DB commit into something that never happened; the client must query the outcome using `Idempotency-Key` or an operation ID.

## 2. Distinguishing "Cancellation" Concepts

| Scenario | Initiated By | Does Server Always Get Immediate Signal? | Desired Outcome |
|---|---|---|---|
| Client closes tab/socket | HTTP client | **No**; server may see it only on read/write | Release resources when detected per business policy |
| Client cancels HTTP request | HTTP client/SDK | Depends on HTTP/1.1, HTTP/2, and framework | Stop waiting, attempt I/O cancel if supported |
| Proxy returns 504/closes upstream | Reverse proxy | Not identical to server-side cancel method | Independent server deadline/cleanup |
| Server request timeout | Servlet async handler or filter | Framework invokes callback/exception per API | Cooperative stop/cancel; send error if writable |
| Outbound HTTP timeout | Server's HTTP client | Knows attempt expired, **unsure what provider did** | Retry/reconcile by idempotency |
| `Future.cancel(true)` | Application | Sends interrupt request if running; doesn't guarantee stop | Code checks interrupt and cleans up |
| `CompletableFuture.cancel(true)` | Application | May just mark future cancelled without interrupting supplier | Needs real task/I/O cancel mechanism |
| Reactor subscription cancel | Subscriber | Operators receive cancel signal depending on source/bridges | Dispose resources and stop emitting downstream |
| `DELETE /operations/{id}` or POST cancel | User/orchestrator | **Explicit HTTP command** persisted durably | Operation state machine and race protection |
| Process kill / node shutdown | Infrastructure | Java `finally` not guaranteed on sudden kill | Leases/timeouts/post-restart recovery |

### Cancelling Processing vs. Cancelling Result Delivery

A request may be cancelled on the **client** while the backend runs to completion at T4. A response may be cut off early after the DB committed. Conversely, the server may finish computing yet fail to send the response because the connection closed. Tests must specify **what is being cancelled**: transport, computation, operation, external attempt, or side-effect publishing.

### Do Not Infer Task State from HTTP Status

- `408 Request Timeout` relates to a request not finishing within the server's timeout handling.
- `504 Gateway Timeout` usually means a gateway/proxy received no timely upstream reply.
- `503 Service Unavailable` may reflect overload/dependency outage per policy—not proof the work rolled back.
- `499` is a **non-standard** code appearing in some reverse proxy logs for client-closed requests; it is not an HTTP response the app can reliably expect clients to receive.
- Once a client closes the connection, the server may be **unable to send any response status**. Never write integration tests expecting Spring Boot to send `499` to a client.
- For explicit cancellation of long-running operations, an API may return `202 Accepted` for the cancel request while `CANCELLED`/`COMPLETED` terminal status is polled later; exact codes belong to the contract.

## 3. Choosing Policy by Business Semantics

There is no universal "always roll back on client disconnect" rule.

| Work Type | Usually Appropriate Policy | Why |
|---|---|---|
| Expensive CPU search/GET with no side effects | Best-effort cooperative abort | Avoid wasting CPU when the user left |
| Slow read-only DB query | Cancel query/deadline if transport/driver supports | Free connections and limit load |
| Uncommitted quote creation | Can roll back on explicit cancel/deadline before commit | Avoid publishing unwanted results |
| Order creation after commit | Do not "undo" merely because response was lost | Use idempotency, result lookup, or compensating command |
| Payment capture/refund | Never auto-reverse by dropping sockets | Provider effect may have occurred; use status/reconciliation |
| 10-minute report export job | Durable operation with state + cancel endpoint | Client can return; job shouldn't be tied to one HTTP socket |
| Kafka consumer handling event | Ack/retry per broker, independent of original HTTP caller | Operation is now background work |
| S3 multipart upload | Abort multipart session if incomplete; clean pending parts | Storage multipart uploads have independent lifecycles |

**Principle:** cancellation policy must be stated in acceptance criteria: what happens pre-commit, what happens post-commit, the deadline to release resources, and which status endpoints clients can query afterward.

## 4. Lifecycle of a Cancelled Request

For short tasks, an in-memory cancellation signal may suffice. For long-running or multi-worker tasks, maintain a **durable state machine**:

```mermaid
stateDiagram-v2
    [*] --> PENDING: command received
    PENDING --> RUNNING: worker claims
    PENDING --> CANCELLED: cancelled before work
    RUNNING --> CANCEL_REQUESTED: explicit cancel
    RUNNING --> COMPLETED: commit succeeded
    RUNNING --> FAILED: unrecoverable error
    CANCEL_REQUESTED --> CANCELLED: cleanup/rollback done
    CANCEL_REQUESTED --> COMPLETED: already passed commit point
    CANCEL_REQUESTED --> FAILED: error requiring investigation
    CANCELLED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
```

`CANCEL_REQUESTED` expresses **intent**; `CANCELLED` is recorded only once the task satisfies the contract's cancellation conditions. If side effects already committed, the operation may end `COMPLETED` despite a cancel request. Reversing committed side effects requires a separate **compensating operation** (e.g., refund/cancel order) with its own identity and audit trail.

### Race: Cancel Arrives Concurrently with Commit

```text
Worker A                     Client B
read state=RUNNING           request CANCEL
perform business write      write state=CANCEL_REQUESTED?
COMMIT?                     response "cancellation accepted"?
```

You cannot solve this race with `if (cancelled)` in Java across multiple JVMs or DB transactions. Define a **linearization point**: e.g., a transaction checks `cancel_requested` under a row lock/version, writes business state and terminal outcome atomically; the cancel command updates state conditionally. Across multiple workers/leases, add fencing/ownership. Test both cancel-wins and commit-wins orderings.

### Idempotency and Terminal States

Repeating a cancel command twice must not delete data twice. `GET /operations/{id}` returns the terminal result once finished rather than relying on "HTTP disconnect" as the source of truth. A cancel request may return `409 Conflict` or the current state if already `COMPLETED` per API contract, but must never overwrite `COMPLETED` with `CANCELLED` just to appease the caller.

## 5. Deadline Propagation: Hard Deadlines, Not Isolated Timeouts

A request with a 2-second budget must not sequentially invoke three outbound clients with 2-second timeouts and retries each, blowing past the caller's budget.

```mermaid
flowchart LR
    REQ["Incoming deadline T+2s"] --> S["Business service"]
    S --> H["Pricing HTTP: <= remaining budget"]
    S --> DB["PostgreSQL: statement/transaction budget"]
    S --> Q["Outbox/job deadline policy"]
```

Each layer computes `remaining = deadline - now` and caps timeouts accordingly with protective upper bounds. If remaining budget reaches 0, **do not initiate a new outbound attempt**. Measure elapsed durations inside one process with a monotonic clock; across processes, establish a timestamp/relative-timeout contract, clock-skew policy, and never trust arbitrary client-supplied deadlines.

### A Simple Deadline Helper

```java
import java.time.Duration;

public final class RequestDeadline {
    private final long stopAtNanos;

    private RequestDeadline(long stopAtNanos) {
        this.stopAtNanos = stopAtNanos;
    }

    public static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget");
        }
        return new RequestDeadline(
            System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = stopAtNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanos));
    }

    public void throwIfExpired() {
        if (remaining().isZero()) {
            throw new RequestAbortedException("Deadline exceeded");
        }
    }
}

final class RequestAbortedException
        extends RuntimeException {
    public RequestAbortedException(String message) {
        super(message);
    }
}
```

This is an **in-process illustration**; `System.nanoTime()` is not a Unix timestamp and cannot be serialized across machines. Guard against overflow on huge budgets; where frameworks provide native context/deadline propagation, prefer those abstractions across I/O and callbacks.

### Timeout Is Not Completed Cancellation

A client `TimeoutException` means only that **the wait expired**. Server-side tasks or SQL queries may still be running. Tests need a **terminal cleanup oracle** (transaction rolled back, task completed, connections released) alongside verifying the client timeout.

## 6. Cooperative Cancellation in Java: Signals Must Be Observed

For compute tasks or business services, a testable pattern passes a stateful token scoped to the **operation attempt** rather than a global flag.

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationSignal {
    private final AtomicBoolean requested = new AtomicBoolean();

    public boolean cancel() {
        return requested.compareAndSet(false, true);
    }

    public boolean isCancellationRequested() {
        return requested.get();
    }

    public void check() {
        if (requested.get() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException(
                "Operation cancelled before commit");
        }
    }
}
```

The application calls `signal.check()` at **meaningful checkpoints**: before outbound calls, after receiving responses, and especially **before business commit**. Long compute loops must check periodically; Java cannot forcefully stop uncooperative code safely.

### Why `interrupt` Alone Is Not Enough

- `Thread.interrupt()` sets the interrupt flag; many blocking methods throw `InterruptedException`, yet **not all network/socket/JDBC drivers** abort immediately.
- If you catch `InterruptedException`, clean up and normally restore the flag with `Thread.currentThread().interrupt()` when not rethrowing directly.
- Never use `Thread.stop()`; it can abort mid-invariant and corrupt state.
- `Future.cancel(true)` **requests** an interrupt on the executor task if possible; a task ignoring interrupts can continue executing business side effects.
- `CompletableFuture.cancel(true)` per JDK semantics marks the future cancelled without necessarily interrupting underlying computation threads. Use explicit cancellation tokens/I/O handles when stopping work matters.
- If a task holds a DB transaction and gets interrupted, verify the transaction manager rolls back when the exception exits; **the interrupt flag alone does not roll back** a transaction.

### Example Compute Loop with Cancellation Checks

```java
long evaluateQuotes(
        java.util.List<Long> prices, CancellationSignal signal) {
    long sum = 0;
    int index = 0;
    for (long value : prices) {
        if ((index++ & 255) == 0) {
            signal.check();
        }
        sum = Math.addExact(sum, value);
    }
    signal.check();
    return sum;
}
```

This performs bounded periodic checks. **It does not guarantee nanosecond-instant abort**, only stopping by the next check; tests can supply millions of items and verify the task stops within a **reasonable deadline** after signalling.

## 7. Resource Ownership: Cancellation Must Close the Right Handles

| Resource | Opened At | Required on Cancel/Failure | What Not to Do |
|---|---|---|---|
| File/S3 `InputStream` | Storage adapter | `close`/`abort` per SDK, release handle | Wait for GC/Finalizer |
| HTTP response `OutputStream` | Servlet container | Let container manage; finish callback cleanly | Arbitrarily close shared response stream |
| AWS S3 SDK `ResponseInputStream` | `getObject` | `close`/`abort` per HTTP transport & read state | Leave unclosed response on client disconnect |
| Outbound HTTP response body | Outbound client adapter | Consume/close or dispose/cancel per framework | Pin leased connections in pool |
| JDBC `Connection` | Transaction manager/`DataSource` | Roll back/end transaction, release connection | Hold connection across long async task |
| JPA persistence context | Framework scope | Never pass lazy entities to async threads | Let async tasks touch closed context |
| Executor `Future` | Executor owner | Cancel/complete, release task capacity | Call cancel and assume work stopped |
| Reactor `DataBuffer` | Reactor/Netty source | Use operators handling discard/release properly | Hold pooled buffers after cancel |
| Kafka consumer/ack | Spring Kafka container | Follow ack/retry policy after commit | Ack before business transaction commits |
| S3 multipart upload | S3 API | Abort incomplete multipart, lifecycle cleanup | Assume process kill runs `finally` |

**Testing rule:** for closeable objects, verify **`close` was called**; for system resources, measure active pools/FDs/connections; for durable side effects, inspect post-transaction/recovery state. An `activeRequests=0` gauge can turn "false green" if code decrements a counter while forgetting to close the stream.

### `try/finally` Pattern for Token-Aware Work

```java
void importStream(
        java.io.InputStream input,
        CancellationSignal cancel,
        java.nio.file.Path root,
        java.nio.file.Path publishedPath) throws java.io.IOException {
    java.nio.file.Path temp = null;
    boolean published = false;
    try (input) {
        temp = java.nio.file.Files.createTempFile(
            root, ".ingest-", ".part");
        try (var target = java.nio.file.Files.newOutputStream(temp)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = input.read(buffer)) != -1) {
                cancel.check();
                if (n > 0) target.write(buffer, 0, n);
            }
        }
        cancel.check();
        // Server-generated destination on same filesystem with unique key.
        java.nio.file.Files.move(
            temp, publishedPath,
            java.nio.file.StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } finally {
        if (!published && temp != null) {
            java.nio.file.Files.deleteIfExists(temp);
        }
    }
}
```

**This demonstrates filesystem cancellation/cleanup**, omitting checksum validation, quotas, and DB metadata. It writes to a temp file, closes output, checks the signal before publishing via `ATOMIC_MOVE` (only where supported by the filesystem), and deletes temp on failure without silently falling back to non-atomic copy. `publishedPath` must be server-generated, never taken directly from a client filename. `input` closes even if temp creation fails. **A race still exists** between `cancel.check()` and `move`: a signal arriving after the check won't stop the move. If strict cancel-wins is needed, define a linearization point/state transaction and compensate post-publish. On process kill, `finally` **is not guaranteed** to run—add orphan cleanup/reconciliation by upload/job ID.

## 8. Synchronous Spring MVC: Client Disconnect Is Not `InterruptedException`

In a synchronous Spring MVC controller:

```java
@PostMapping("/api/quotes")
ResponseEntity<QuoteResponse> create(
        @RequestBody QuoteRequest request) {
    QuoteResponse quote = quoteService.create(request);
    return ResponseEntity.status(201).body(quote);
}
```

If the client closes the connection while `quoteService.create(...)` is blocked on an outbound HTTP client, the servlet thread **can keep running**. Servers typically detect disconnects only when attempting to read unread request body bytes or write the response. A proxy returning 504 also does not automatically interrupt the running worker. Therefore:

1. Never rely solely on socket close to cancel transactional business side effects when the framework gives no such guarantee.
2. Enforce server-side deadlines and downstream timeouts to bound work.
3. Where business cancellation must be guaranteed, provide an **explicit cancellation command** with durable state.
4. For long operations, prefer `202 Accepted + operationId` with cancellable background workers instead of holding HTTP sockets for 10 minutes.
5. If writing the response throws `IOException`, clean up outputs/resources—remembering the DB may already have committed, so never blindly retry the transaction as if it hadn't succeeded.

### External Blocking I/O Must Have Independent Timeouts

`RestClient`/`RestTemplate`, Apache HTTP Client, and JDK `HttpClient` have differing connect/read timeout semantics. Configure request/response deadlines at the client adapter so a blocking read never stalls a servlet thread forever. Remember that a client timeout exception does not prove the provider never received the command; for mutating POSTs, use idempotency and reconciliation.

## 9. Asynchronous Spring MVC: `DeferredResult` and Completion Events

`DeferredResult<T>` releases the servlet container thread while an executor processes in the background. It provides timeout/error/completion callbacks, but **no guaranteed, instantaneous "client disconnected" callback** across all Servlet containers and transports.

A **test-oriented** adapter owning its cancellation handle:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.Future;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.context.request.async.DeferredResult;

@RestController
class AsyncQuoteController {
    private final java.util.concurrent.ExecutorService workers;
    private final QuoteService service;

    AsyncQuoteController(
            java.util.concurrent.ExecutorService workers,
            QuoteService service) {
        this.workers = workers;
        this.service = service;
    }

    @GetMapping("/api/quotes/preview")
    DeferredResult<ResponseEntity<QuoteResponse>> preview() {
        var result =
            new DeferredResult<ResponseEntity<QuoteResponse>>(2_000L);
        var cancel = new CancellationSignal();

        Future<?> work = workers.submit(() -> {
            try {
                QuoteResponse quote = service.preview(cancel);
                result.setResult(ResponseEntity.ok(quote));
            } catch (CancellationException e) {
                // Do not assume the response can still be written.
                result.setErrorResult(e);
            } catch (Exception e) {
                result.setErrorResult(e);
            }
        });

        result.onTimeout(() -> {
            cancel.cancel();
            work.cancel(true);
            result.setErrorResult(
                new RequestAbortedException("Preview timed out"));
        });

        result.onError(error -> {
            cancel.cancel();
            work.cancel(true);
        });

        // onCompletion also fires after normal completion;
        // do not use it to claim "client cancelled".
        result.onCompletion(() -> {
            // Idempotent release of per-request handles/metrics.
        });
        return result;
    }
}
```

**Preconditions:** this is an illustrative skeleton requiring `QuoteService`, `QuoteResponse`, a bounded `ExecutorService` bean with teardown, MVC async config, exception mapping, and real testing against your Servlet container. `onError` and `onTimeout` follow the Spring MVC async lifecycle; network disconnects may not fire them immediately while work isn't touching the socket. `setResult`/`setErrorResult` can lose a race if the request already completed; handle `false`/ignored returns and never treat setting a response as a delivery receipt.

### Common Pitfalls

- `onCompletion` runs on normal completion too—never count every completion as cancellation.
- `work.cancel(true)` does not prove running I/O stopped; the service must cooperate and clients need timeouts.
- A cancelled `Future` can report `isDone=true` while the task ignores interrupts and keeps running. Use a separate completion probe / active-worker metric.
- Never let an `ExecutorService` spawn thousands of unbounded threads per request.
- Never open `@Transactional` on the request thread expecting the worker thread to share it: transaction contexts do not automatically cross executor threads.

## 10. `StreamingResponseBody`: Cancelling Mid-Response Delivery

`StreamingResponseBody` streams large files or reports on GET requests inside an async task. Cancellation is typically detected **while writing to the output stream**.

```java
import java.io.InputStream;
import java.io.IOException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

ResponseEntity<StreamingResponseBody> streamReport(String reportKey) {
    StreamingResponseBody body = output -> {
        try (InputStream source = reportStore.open(reportKey)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = source.read(buffer)) != -1) {
                if (n > 0) {
                    output.write(buffer, 0, n);
                    output.flush();
                }
            }
        }
        // Container owns HTTP output stream: do not close it manually.
    };

    return ResponseEntity.ok().body(body);
}
```

When the client aborts, `output.write`/`flush` **may** throw `IOException`; `try-with-resources` closes `source`. However, the server **cannot switch 200 to an error JSON** once headers/body bytes have started streaming. Emit `stream_aborted` metrics, bytes sent/attempted, active stream counters, and support caller-side checksums. Never spawn another job to "retry" a closing response; clients can re-issue GET or use HTTP Range per contract.

### Testing Requires Two Layers

1. **Deterministic callback test:** pass an `OutputStream` throwing `IOException` after N bytes and assert `source` closes in `finally`. This verifies Java cleanup logic, not TCP behavior.
2. **Real HTTP test:** `@SpringBootTest(RANDOM_PORT)` where a client reads part of the body and closes the stream/socket; await latch/metrics proving the callback stopped and closed the source. Never assert only that the client called `close`: that is a client action, **not proof the server noticed it**.

If the server is blocked reading S3 when the client closes the socket, abort detection may wait until the next write. Pair callbacks with storage read timeouts and bounded executors.

## 11. Spring WebFlux: Subscription Cancellation Is Explicit, Not System-Wide Rollback

In a Reactor pipeline, when a subscriber calls `cancel()`, upstream operators receive the cancellation signal and can dispose resources or halt emission. Unlike synchronous MVC, the **subscription model** exposes cancellation directly within the pipeline. Even so, wrapping a blocking library unaware of cancellation allows I/O to continue until timeout.

### Lifecycle-Bound Reactive Resource Example

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

AtomicBoolean cancelled = new AtomicBoolean();
AtomicBoolean cleaned = new AtomicBoolean();

Flux<Integer> stream = Flux.<Integer>create(sink -> {
    sink.onCancel(() -> cancelled.set(true));
    sink.onDispose(() -> cleaned.set(true));
    sink.next(1);
    // Do not call complete: subscriber cancels intentionally.
}).doFinally(signal -> {
    if (signal == SignalType.CANCEL) {
        cancelled.set(true);
    }
});
```

Testing with `reactor-test`:

```java
import reactor.test.StepVerifier;
import static org.assertj.core.api.Assertions.assertThat;

StepVerifier.create(stream)
    .expectNext(1)
    .thenCancel()
    .verify();

assertThat(cancelled.get()).isTrue();
assertThat(cleaned.get()).isTrue();
```

**Proven:** the real subscription received cancellation and cleanup hooks fired. **Not yet proven:** that the Netty TCP connection closed promptly, an active R2DBC statement aborted, an external blocking HTTP call stopped, or a DB commit rolled back.

### Reactive Resources Must Clean Up on Cancel, Error, and Complete

`Flux.usingWhen(...)`/`Mono.usingWhen(...)` handles asynchronous resources needing cleanup across **complete, error, and cancel**. `doFinally` fits metrics/cleanup callbacks, though it won't automatically free pooled `DataBuffer`s if you retained references outside framework discard semantics. In Spring WebFlux, use standard `WebClient`/`ServerResponse` body handling and track `DataBuffer` ownership; never stash buffers in a global list and cancel the subscriber without releasing them.

### Anti-Pattern When Wrapping Blocking Code

```java
Mono.fromCallable(() -> blockingJdbcCall())
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn(boundedElastic())` offloads blocking work off the event loop—**it does not make JDBC calls cancellable I/O**. If the subscriber cancels mid-query, behavior depends on scheduler/driver interruption and JDBC query timeouts. For transactional DB mutations, rely on commit/rollback/idempotency policies rather than equalling subscriber cancel with rollback.

### Outbound `WebClient` Cancellation

`WebClient` uses reactive HTTP clients capable of disposing subscriptions and freeing connections per implementation contract. Still, a `POST` that reached the provider prior to cancellation **can commit remotely**. Even if the app stops reading the response, use idempotency keys/reconciliation for mutations; for read-only GETs, cancellation helps save network and pool capacity.

## 12. PostgreSQL: Cancellation Before Commit vs. After Commit

A business transaction rolls back only if it has **not yet committed** and exception/rollback handling executes properly. Example:

```mermaid
sequenceDiagram
    participant T as Request worker
    participant PG as PostgreSQL
    participant C as Cancellation controller
    T->>PG: BEGIN
    T->>PG: INSERT quote Q
    C->>T: cancel signal
    T->>T: check cancellation => exception
    T->>PG: ROLLBACK
    PG-->>T: No committed Q
    Note over T,PG: If COMMIT succeeded before cancel, it cannot be undone
```

### Spring `@Transactional` and Unchecked Cancellation Exceptions

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class QuoteTransactionService {
    private final JdbcTemplate jdbc;
    private final CancellationTestGate gate;

    public QuoteTransactionService(
            JdbcTemplate jdbc, CancellationTestGate gate) {
        this.jdbc = jdbc;
        this.gate = gate;
    }

    @Transactional
    public void createQuote(
            UUID commandId, CancellationSignal cancel) {
        cancel.check();
        jdbc.update("""
            INSERT INTO quotes(id, status)
            VALUES (?, 'CREATING')
            """, commandId);

        // Test-only hook: pause after INSERT but before COMMIT.
        gate.pauseBeforeCommit(commandId);

        cancel.check();
        jdbc.update("""
            UPDATE quotes
               SET status = 'READY'
             WHERE id = ?
            """, commandId);
        // Spring interceptor commits after method returns.
    }
}
```

**Preconditions:** `CancellationTestGate` exists only in test configuration and is a no-op in production (or injected via an interface with a no-op implementation). Never hold DB transactions open waiting on users or latches in production. The hook solely creates a **deterministic fault point** for integration tests. `CancellationSignal.check()` throws unchecked `CancellationException`; Spring rolls back on unchecked exceptions by default when invoked through the proxy.

### Why Inspect Transactions from Another Connection?

If the test method itself is `@Transactional` and queries SQL on the same thread/connection, it sees uncommitted rows and misinterprets persistence. Here, the business method executes on a **dedicated worker thread** in its own transaction; JDBC on the JUnit thread (read committed) verifies the row is invisible while paused and still absent after cancellation/rollback.

### Transactions Protect Only One Local Database

If `createQuote` calls a payment provider, publishes to Kafka, or writes to S3 between two SQL statements, Spring rolling back PostgreSQL **does not undo those external side effects**. Explicitly define transaction managers and resource ownership; two distinct DataSources/transaction managers do not share atomicity automatically. For events to publish, insert an outbox row inside the same PostgreSQL transaction and let a publisher deliver it afterward.

## 13. Durable Operations: Resolving Cancel vs. Commit via Conditional Updates

For multi-minute operations, an in-memory `CancellationSignal` is insufficient. If a pod restarts, the signal vanishes; a new worker must consult durable DB state to decide whether to continue.

Illustrative schema:

```sql
CREATE TABLE operations (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'PENDING','RUNNING','CANCEL_REQUESTED',
            'CANCELLED','COMPLETED','FAILED')),
    cancel_requested BOOLEAN NOT NULL DEFAULT false,
    owner_token BIGINT NOT NULL DEFAULT 0,
    result_ref TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_operations_pending
    ON operations(status, updated_at);
```

### Cancel Command

```sql
UPDATE operations
   SET cancel_requested = true,
       status = CASE
           WHEN status = 'RUNNING' THEN 'CANCEL_REQUESTED'
           WHEN status = 'PENDING' THEN 'CANCEL_REQUESTED'
           ELSE status
       END,
       updated_at = now()
 WHERE id = :operationId
   AND tenant_id = :authorizedTenantId
   AND status IN ('PENDING','RUNNING','CANCEL_REQUESTED')
RETURNING status, cancel_requested;
```

If this query affects 0 rows, distinguish **not found / unauthorized / already terminal** per disclosure policy. A cancel command must never change `COMPLETED` to `CANCELLED`; callers receive the real terminal status or issue a compensating command.

### Worker Terminal Transition

When finishing, the worker checks both **ownership** and cancel state (e.g., via row-level lock or optimistic version) and transitions transactionally:

```sql
UPDATE operations
   SET status = 'COMPLETED',
       result_ref = :resultRef,
       updated_at = now()
 WHERE id = :operationId
   AND owner_token = :myOwnerToken
   AND status = 'RUNNING'
   AND cancel_requested = false;
```

Only when `UPDATE` affects one row is the transition accepted under this policy. On 0 rows, read the state and handle `CANCEL_REQUESTED`, lost lease, or terminal state—**never** emit "completed" as if the transition succeeded.

**Limitation of this SQL:** if the worker executed an external non-transactional side effect **before** the conditional update, a terminal cancel may coexist with an already-triggered external effect. Keep DB mutations and state transitions in the same transaction whenever possible, or use durable intents and reconciliation across separate commit domains.

### Fencing on Lease Expiration

If Worker A pauses, its lease expires, and Worker B claims the operation, A must not later commit stale state. Increment `owner_token` on every claim/lease transfer and require the current token on all terminal updates. This guards PostgreSQL against stale-owner writes, though external providers still need idempotency or their own fencing if they accept calls from both A and B.

## 14. Outbound HTTP: Timeouts Do Not Reveal What the Provider Did

Scenario:

```mermaid
sequenceDiagram
    participant API as Quote API
    participant P as Pricing/Payment provider
    participant DB as PostgreSQL
    API->>P: POST /reserve, Idempotency-Key=cmd-123
    P->>P: Commit reservation
    Note over P,API: Response lost / client timeout
    API-->>API: TimeoutException
    API->>DB: Mark operation UNKNOWN/PENDING_RECONCILIATION
    API->>P: GET status by idempotency key (if supported)
    P-->>API: Reservation already created
    API->>DB: Resolve final outcome
```

**Never retry a non-idempotent POST solely because you caught `SocketTimeoutException`.** Two paths apply:

- **Read-only / contract-idempotent:** bounded retry within remaining overall deadline, guarding against retry storms.
- **Side-effecting mutation:** reuse the same idempotency key, look up provider status, and reconcile; if the provider lacks status lookup, keep `UNKNOWN`/manual review rather than declaring `CANCELLED`.

### Three Levels of Evidence

| Test | Evidence Obtained | Not Yet Proven |
|---|---|---|
| Mock `PricingClient` throws timeout | Business error mapping on timeout | Real HTTP request, connection, or cancellation |
| Slow WireMock/HTTP stub | Real HTTP client timeout/retry config, headers | Real production provider commit/side effect |
| Stateful stub records receipt then drops response | App retry/reconcile with same key, logical effect count | Unsimulated live provider quirks |

For HTTP clients, timeouts span connection acquisition, connect, TLS handshake, response read, and total call. Tests must inject the fault **after the request arrives** if verifying "provider acted then response was lost," rather than stopping the stub before any bytes reach the server.

### Deadlines and Retries Must Not Multiply Unboundedly

If an incoming deadline is 2 seconds, outbound `readTimeout=5s`, and retry is 3 attempts, responses arrive long after the caller gave up. Propagate remaining budgets, cap attempts, and apply retry/backoff only to genuine transient faults. If a provider's `Retry-After` exceeds the remaining budget, defer work or fail cleanly rather than sleeping on the request thread past the deadline.

## 15. Kafka/Outbox: Client Cancel Cannot Delete Committed Events

Suppose the API inserts quote + outbox inside one PostgreSQL transaction:

```sql
BEGIN;
INSERT INTO quotes(id, status) VALUES (:id, 'READY');
INSERT INTO quote_outbox(event_id, quote_id, type)
VALUES (:eventId, :id, 'QuoteReady');
COMMIT;
```

Once committed, the Kafka publisher is responsible for emitting the event per retry policy. If the client closes its connection right after the DB commits, do not delete the outbox row to pretend the request was "cancelled." If business rules permit cancelling a committed quote, model it as a **new business command** (e.g., `QuoteCancelled`) with its own transaction/outbox event, handling consumer ordering and idempotency.

### Failure Timeline

| Cancel Point | Quote DB | Outbox | Kafka | What to Do |
|---|---|---|---|---|
| Before transaction | Absent | Absent | Absent | Stop computing, release resources |
| Mid-transaction, before COMMIT | Rolled back if policy/hook catches in time | Rolled back with tx | Absent from this tx | Idempotent command retry |
| After COMMIT, before publisher | READY | Pending event | Uncertain | Query outcome; publisher retries |
| After Kafka ack, before response | READY | Likely published | Record exists | Never re-execute command just because response dropped |
| Client cancels waiting on consumer | READY | Committed | Consumer may still be running | Never treat downstream as cancelled without explicit command |

**Kafka EOS** within Kafka transactions does not create a distributed transaction across PostgreSQL or HTTP clients. Consumers must deduplicate when the outbox publisher retries. Client-side `cancel()` is not a Kafka offset ack and does not halt listeners.

## 16. Large Files, S3, and Background Tasks: Each Cancels Differently

### Incomplete Multipart Uploads

When a client/app aborts before `CompleteMultipartUpload`, call `AbortMultipartUpload` per provider API and retain lifecycle rules to clean up orphaned parts after process kills. If `CompleteMultipartUpload` succeeded yet the response was lost, never assume the object doesn't exist; inspect upload session/object metadata and reconcile.

### HTTP Downloads

When a client aborts mid-download, close the source `InputStream`/S3 `ResponseInputStream`, release the connection, and finish the callback. Never claim the client received everything just because the server wrote bytes. If Range requests are supported, handle `206`/`416` and object version consistency explicitly.

### Enqueued Background Jobs

If the API returned `202 Accepted` with `operationId` and enqueued a job, the HTTP socket no longer governs its lifecycle. The job finishing **after the browser closes** may be the exact desired behavior. To stop it, expose explicit `POST /operations/{id}/cancel` or equivalent orchestration; workers poll durable state/leases, clean up, and write terminal state.

### Batch Chunks Mid-Transaction

Cancelling a Spring Batch job after several chunks committed does not roll back earlier chunks on `STOPPED`/cancel. Reader checkpoints, `JobRepository`, and business idempotency govern restarts. Never call `Thread.stop` or kill threads holding locks; use framework stop/interrupt/cooperative completion hooks and verify `JobExecution`/DB state afterward.

## 17. Designing Tests at the Right Boundary

| Test | Real Dependencies | Injected Fault | Oracle |
|---|---|---|---|
| Cooperative service test | JVM threads + signal | Cancel at latch | Task exits, cleans up, stops computing |
| JDBC transaction test | Spring proxy/tx + PostgreSQL | Cancel after INSERT, before COMMIT | Zero committed rows |
| Commit-wins test | Spring tx + PostgreSQL | Cancel immediately after COMMIT | READY row remains, lookup/idempotency works |
| WebFlux operator test | Reactor publisher/subscription | `StepVerifier.thenCancel` | `doFinally(CANCEL)` / cleanup hook |
| MVC async timeout test | Real servlet async config/executor | Async timeout | Signal/cancel invoked, worker eventually finishes |
| HTTP disconnect test | `RANDOM_PORT` + socket/client | Close response while server writes | Source closed, callback terminal, pool restored |
| Pricing HTTP timeout | Real HTTP client + stub | Slow/cut response after receipt | Bounded timeout, attempt count |
| External mutation response-lost | Stateful provider stub | Provider commits then drops response | Idempotency key, single logical effect |
| Kafka/outbox | PostgreSQL + broker + listener | Cancel after DB commit, before publish | Outbox preserved, consumer eventually processes |
| Durable operation cancel | PostgreSQL state + 2 workers | Cancel/commit race | Single terminal outcome, no duplicate side effects |
| Crash recovery | Separate process/container + DB | Kill worker while RUNNING | Lease expiry/reclaim or consistent terminal state |

A test **does not need every dependency live** to be valuable. However, clearly document what is real and what is substituted. A service test using `CancellationSignal` must never be labeled "HTTP client disconnect integration" if no real HTTP socket exists.

## 18. JUnit 5 + PostgreSQL Testcontainers: Pre-Commit Cancel Must Roll Back

To strike the **exact failure boundary** without random timing, use two latches:

- `entered` counts down after `INSERT` runs in the transaction, before the service returns/commits.
- `release` lets the JUnit thread choose **cancel-wins** or **commit-wins**.

### Test-Only Hook

```java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CancellationException;

interface CancellationTestGate {
    void pauseBeforeCommit(UUID commandId);
}

final class ControlledCommitGate
        implements CancellationTestGate {
    static final class Gate {
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);
    }

    private final ConcurrentHashMap<UUID, Gate> gates =
        new ConcurrentHashMap<>();

    Gate install(UUID id) {
        Gate gate = new Gate();
        if (gates.putIfAbsent(id, gate) != null) {
            throw new IllegalArgumentException("Duplicate gate");
        }
        return gate;
    }

    void remove(UUID id) {
        gates.remove(id);
    }

    @Override
    public void pauseBeforeCommit(UUID id) {
        Gate gate = gates.get(id);
        if (gate == null) return; // No-op when not part of scenario.
        gate.entered.countDown();
        try {
            if (!gate.release.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Gate timeout");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new CancellationException(
                "Interrupted while awaiting test gate");
        }
    }
}
```

In production, `CancellationTestGate` must be replaced by a **no-op hook** or stripped from production builds; never put test latches into live business flows. Test beans are for observation/fault injection, not production design recommendations.

### Schema and Test Configuration

```sql
CREATE TABLE quotes (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL
        CHECK (status IN ('CREATING', 'READY')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

```java
import java.util.UUID;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(QuoteCancellationPostgresIT.Hooks.class)
class QuoteCancellationPostgresIT {
    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("quotes_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", pg::getJdbcUrl);
        p.add("spring.datasource.username", pg::getUsername);
        p.add("spring.datasource.password", pg::getPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Hooks {
        @Bean
        ControlledCommitGate controlledCommitGate() {
            return new ControlledCommitGate();
        }
    }

    @Autowired QuoteTransactionService service;
    @Autowired ControlledCommitGate gate;
    @Autowired JdbcTemplate jdbc;

    long committedCount(UUID id) {
        return jdbc.queryForObject(
            "SELECT count(*) FROM quotes WHERE id = ?",
            Long.class, id);
    }

    @Test
    void cancelBeforeCommitRollsBackWholeTransaction()
            throws Exception {
        UUID id = UUID.randomUUID();
        CancellationSignal cancel = new CancellationSignal();
        ControlledCommitGate.Gate controls = gate.install(id);
        var workers = Executors.newSingleThreadExecutor();
        try {
            var future = workers.submit(
                () -> service.createQuote(id, cancel));
            assertThat(controls.entered.await(
                10, TimeUnit.SECONDS)).isTrue();

            // INSERT sits inside an uncommitted transaction.
            assertThat(committedCount(id)).isZero();

            cancel.cancel();
            controls.release.countDown();

            ExecutionException thrown = assertThrows(
                ExecutionException.class,
                () -> future.get(10, TimeUnit.SECONDS));
            assertThat(thrown.getCause())
                .isInstanceOf(CancellationException.class);

            assertThat(committedCount(id)).isZero();
        } finally {
            controls.release.countDown();
            workers.shutdownNow();
            gate.remove(id);
        }
    }

    @Test
    void cancellationAfterCommitDoesNotUndoReadyQuote()
            throws Exception {
        UUID id = UUID.randomUUID();
        CancellationSignal cancel = new CancellationSignal();
        ControlledCommitGate.Gate controls = gate.install(id);
        var workers = Executors.newSingleThreadExecutor();
        try {
            var future = workers.submit(
                () -> service.createQuote(id, cancel));
            assertThat(controls.entered.await(
                10, TimeUnit.SECONDS)).isTrue();

            controls.release.countDown();
            future.get(10, TimeUnit.SECONDS); // Transaction already returned.
            cancel.cancel(); // Too late to roll back commit.

            assertThat(committedCount(id)).isEqualTo(1);
            String status = jdbc.queryForObject(
                "SELECT status FROM quotes WHERE id = ?",
                String.class, id);
            assertThat(status).isEqualTo("READY");
        } finally {
            controls.release.countDown();
            workers.shutdownNow();
            gate.remove(id);
            jdbc.update(
                "DELETE FROM quotes WHERE id = ?", id);
        }
    }
}
```

### Preconditions to Run the Example

This is an **illustrative integration skeleton**, not pre-compiled or executed in this repository. It requires Java 17+, JUnit Jupiter, AssertJ, `spring-boot-starter-jdbc`/transactions, PostgreSQL JDBC, Testcontainers PostgreSQL, Spring TestContext, and a migration creating `quotes`. `QuoteTransactionService` and `CancellationSignal` come from sections 6 and 12. Spring Boot component scanning must pick up the service; the test imports `Hooks` to satisfy `CancellationTestGate`. Never annotate these JUnit methods `@Transactional` so worker commits aren't hidden.

**Important observation bug:** when the `@Transactional` service throws `CancellationException` after `INSERT`, the transaction interceptor rolls back and returns the JDBC connection. If you instantiate the service with `new` instead of using the Spring proxy bean, `@Transactional` never runs and the test leaks a committed row. Running against real PostgreSQL exposes this defect immediately.

### What Is and Is Not Proven

- **Proven:** real DB connection/transaction; uncommitted data invisible from another JUnit thread; cancel before commit rolls back; cancel after commit preserves the READY row.
- **Not yet proven:** real HTTP disconnect, cancelling a blocked JDBC query, HTTP client connection pool release, or Kafka consumer delivery.
- **Not yet proven:** machine crash mid-commit; `Future.get` completing here proves only that the task returned/threw and the interceptor handled the transaction inside the JVM.

### Why Not Call `future.cancel(true)` to Drive the Cancel-Wins Test?

Calling `future.cancel(true)` before `future.get` can make the future throw `CancellationException` **immediately when marked cancelled**, while the business thread is still running. Assertions right after `future.cancel` could race ahead of DB commit/rollback. Using **signal + gate release + `future.get` awaiting task exit** protects the committed-DB oracle. To test `Future.cancel` specifically, use an independent completion probe rather than `Future.isCancelled()`.

## 19. Testing Cancellation of a Blocking JDBC Query: Separate Signal from Query Cancel

`CancellationSignal.check()` runs only after the Java thread returns from a JDBC call. While blocked on a row lock or slow query, toggling the token won't stop the driver until JDBC returns, keeping the connection held.

Depending on database and driver, options include:

- `PreparedStatement.setQueryTimeout(seconds)` / `JdbcTemplate.setQueryTimeout` with bounds, verifying real driver behavior.
- PostgreSQL `statement_timeout`/transaction timeouts or driver-level statement cancel where supported.
- Pool acquisition timeouts and transaction timeout/rollback policies.
- `Statement.cancel()` if the app owns the statement handle and the driver supports it.
- Bounding concurrent long-running requests to protect connection pools.

### PostgreSQL Lock-Wait Scenario

```text
Connection A: BEGIN; UPDATE account SET ... WHERE id=X; hold lock
Connection B: BEGIN; UPDATE account SET ... WHERE id=X; blocked
Test: request B cancelled / deadline expires
Expected: B commits no mutation, holds no lock/pool connection indefinitely
Release A: COMMIT/ROLLBACK in finally
Verify: B transaction terminal, pool healthy, DB state accurate
```

Use **two independent connections** and a latch ensuring A holds the lock before B starts. Setting `statement_timeout` makes PostgreSQL return a query-cancellation SQLSTATE; transaction B enters an aborted state and must roll back. Never treat a Mockito-thrown timeout exception as proof the driver sent a cancel packet or PostgreSQL released the lock.

### JDBC Cancellation Also Races with Commit

A query may complete right as `cancel()` fires, letting the transaction commit. Never claim "the user cancelled so the DB definitely didn't write" unless enforced by pre-commit checks or conditional updates. For money, orders, and invoices, verify final outcomes via operation ID and business idempotency rather than an in-JVM boolean.

## 20. HTTP Socket Disconnect Test with `RANDOM_PORT`

To test **real disconnects**, use an HTTP client that **reads part of the body and actively closes the socket**—never use `MockMvc` as TCP evidence.

### Server Fixture: Deterministic Callback Breakpoint

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

final class DownloadProbe {
    final CountDownLatch firstChunkSent = new CountDownLatch(1);
    final CountDownLatch allowMoreWrites = new CountDownLatch(1);
    final CountDownLatch finished = new CountDownLatch(1);
    final AtomicBoolean inputClosed = new AtomicBoolean();
    final AtomicBoolean writeFailed = new AtomicBoolean();
}

@RestController
class CancellationDownloadFixture {
    private final DownloadProbe probe;
    CancellationDownloadFixture(DownloadProbe probe) {
        this.probe = probe;
    }

    @GetMapping("/it/slow-download")
    ResponseEntity<StreamingResponseBody> download() {
        StreamingResponseBody body = output -> {
            byte[] chunk = new byte[64 * 1024];
            try {
                // In production, replace with try-with-resources
                // on a real InputStream/S3 stream.
                output.write(chunk);
                output.flush();
                probe.firstChunkSent.countDown();
                if (!probe.allowMoreWrites.await(
                        10, TimeUnit.SECONDS)) {
                    throw new IOException("Test release timeout");
                }
                for (int i = 0; i < 256; i++) {
                    output.write(chunk);
                    output.flush();
                }
            } catch (IOException e) {
                probe.writeFailed.set(true);
                throw e;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException(
                    "Interrupted while streaming", e);
            } finally {
                probe.inputClosed.set(true);
                probe.finished.countDown();
            }
        };
        return ResponseEntity.ok().body(body);
    }
}
```

In this fixture `inputClosed` is actually a **callback cleanup flag**, not a tracker on a real file stream; do not cite it alone as proof an S3 `ResponseInputStream` closed. In production-like tests, open an actual `InputStream` inside the callback, wrap it to record `close`, and inspect SDK connection pools.

### HTTP Client Reads Partially Then Closes

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CancellationDownloadHttpIT {
    @LocalServerPort int port;
    @Autowired DownloadProbe probe;

    @Test
    void closingHttpBodyEventuallyReleasesServerCallback()
            throws Exception {
        var request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:" + port +
                "/it/slow-download"))
            .timeout(Duration.ofSeconds(20))
            .GET()
            .build();
        var client = HttpClient.newHttpClient();
        try {
            HttpResponse<java.io.InputStream> response =
                client.send(request,
                    HttpResponse.BodyHandlers.ofInputStream());
            assertThat(response.statusCode()).isEqualTo(200);
            assertThat(probe.firstChunkSent.await(
                10, TimeUnit.SECONDS)).isTrue();

            try (var body = response.body()) {
                assertThat(body.read()).isNotEqualTo(-1);
                // Intentionally stop before reading full body.
            } // Client closes response body.
        } finally {
            probe.allowMoreWrites.countDown();
        }

        assertThat(probe.finished.await(
            15, TimeUnit.SECONDS)).isTrue();
        assertThat(probe.inputClosed.get()).isTrue();
    }
}
```

**Preconditions:** register the fixture controller and `DownloadProbe` in the Spring test context (`@Import`/`@TestConfiguration` or test-only component scan). For multiple test methods or parallel runs, allocate a separate probe per scenario; this shows a single method. Configure Spring MVC async `TaskExecutor` and bounded timeouts. Java `HttpClient` communicates over real TCP sockets, though implementations may buffer bytes and FIN/RST delivery timing varies.

**Proper oracle:** verify the client body closed, the server callback reached terminal state, and cleanup ran. Do not **require** `writeFailed=true` across every Servlet container/OS: the server may not detect abort immediately or may finish its write loop before the transport errors. If the requirement is "cancel stops computation early," add an explicit signal or server-side deadline; HTTP disconnect alone is insufficient.

### Real Source Stream Variant

Add a `TrackingInputStream` with a `close` latch inside `StreamingResponseBody`; open the source **inside the callback** and close via `try-with-resources`. On write `IOException` or cancellation, assert `closeLatch` opens within deadline. If backed by S3, combine leased-connection metrics with a subsequent GET verifying the pool didn't exhaust after repeated cancellations.

## 21. Testing Outbound HTTP Timeouts and "Provider Committed, Response Lost"

Two failure modes are frequently conflated:

1. **Request never reached provider** (e.g., DNS/connect failed): generally no external side effect, though transport attempts must still be tracked.
2. **Provider received and processed request**, then response was delayed/lost: external effects **may have committed**, even though the client throws timeout.

For the second scenario, the HTTP stub needs a **stateful effect store** instead of calling `WireMock.stubFor(... fixedDelay(...))` and pretending the provider ran business logic.

### Illustrative Stateful HTTP Stub Using JDK `HttpServer`

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class StatefulReserveStub implements AutoCloseable {
    private final HttpServer server;
    private final ConcurrentHashMap<String, UUID> effects =
        new ConcurrentHashMap<>();
    final CountDownLatch providerCommitted =
        new CountDownLatch(1);
    final CountDownLatch releaseResponse =
        new CountDownLatch(1);

    StatefulReserveStub() throws Exception {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/reserve", exchange -> {
            try {
                String key = exchange.getRequestHeaders()
                    .getFirst("Idempotency-Key");
                if (key == null || key.isBlank()) {
                    exchange.sendResponseHeaders(400, -1);
                    return;
                }

                // Simulated "commit" inside stateful stub.
                effects.computeIfAbsent(key, k -> UUID.randomUUID());
                providerCommitted.countDown();
                if (!releaseResponse.await(10, TimeUnit.SECONDS)) {
                    exchange.sendResponseHeaders(504, -1);
                    return;
                }

                byte[] body = effects.get(key).toString()
                    .getBytes(java.nio.charset.StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(201, body.length);
                exchange.getResponseBody().write(body);
            } catch (Exception ignored) {
                // Client may have timed out and closed socket.
            } finally {
                exchange.close();
            }
        });
        server.start();
    }

    String baseUrl() {
        return "http://127.0.0.1:" +
            server.getAddress().getPort();
    }

    int logicalEffects() {
        return effects.size();
    }

    @Override
    public void close() {
        releaseResponse.countDown();
        server.stop(0);
    }
}
```

This is a **protocol-level test double**: "commit" is simulated in a `ConcurrentHashMap`, not a live payment/booking database. It enforces **the request reached the provider before the response was lost**. Never cite this stub as proof that the production provider supports idempotency.

### JUnit Scenario

```java
@Test
void providerMayCommitBeforeClientReadTimeout()
        throws Exception {
    try (var provider = new StatefulReserveStub()) {
        String key = "reserve-" + UUID.randomUUID();
        var client = java.net.http.HttpClient.newHttpClient();
        var request = java.net.http.HttpRequest.newBuilder()
            .uri(java.net.URI.create(
                provider.baseUrl() + "/reserve"))
            .timeout(java.time.Duration.ofMillis(400))
            .header("Idempotency-Key", key)
            .POST(java.net.http.HttpRequest.BodyPublishers
                .ofString("{}"))
            .build();

        var pool = java.util.concurrent.Executors
            .newSingleThreadExecutor();
        try {
            var first = pool.submit(() ->
                client.send(request,
                    java.net.http.HttpResponse.BodyHandlers.ofString()));
            assertThat(provider.providerCommitted.await(
                5, TimeUnit.SECONDS)).isTrue();

            assertThatThrownBy(() -> first.get(
                5, TimeUnit.SECONDS))
                .hasCauseInstanceOf(
                    java.net.http.HttpTimeoutException.class);

            assertThat(provider.logicalEffects()).isEqualTo(1);

            provider.releaseResponse.countDown();
            var retry = client.send(request,
                java.net.http.HttpResponse.BodyHandlers.ofString());
            assertThat(retry.statusCode()).isEqualTo(201);
            assertThat(provider.logicalEffects()).isEqualTo(1);
        } finally {
            provider.releaseResponse.countDown();
            pool.shutdownNow();
        }
    }
}
```

**Imports:** JUnit 5 `@Test`, AssertJ `assertThat`/`assertThatThrownBy`, `UUID`, and `TimeUnit`. Verify client/server read timeout support on your JDK/transport. If the timeout is too short, startup/JIT jitter can fail before the stub receives the request; the `providerCommitted` latch guarantees *provider processed* occurred before observing timeout. In CI, keep comfortable margins between readiness and timeouts and coordinate with gates rather than picking 1 ms and inferring from `IOException`.

**Lesson:** a timeout exception cannot turn `logicalEffects=1` back into `0`. If a provider lacks idempotency keys, retrying produces `logicalEffects=2`; good tests expose this and enforce reconciliation/manual review.

### Distinguishing Downstream GET vs. POST Cancellation

For side-effect-free GETs, aborting I/O early is beneficial. For mutating POST create/capture calls, closing the response stream may only discard visibility of the outcome without cancelling the provider's transaction. Hence operation state should become `PENDING_RECONCILIATION` or `UNKNOWN`, not `CANCELLED`.

## 22. Explicit Cancellation vs. Concurrent Commit: Testing PostgreSQL Conditional State

For durable operations, two threads/JVMs race: the worker tries to complete while the user requests cancel. Write two **explicitly ordered** tests:

### Cancel-Wins

```text
Given operation O status=RUNNING, owner_token=7
When cancel transaction updates CANCEL_REQUESTED and COMMITs
And worker runs conditional terminal UPDATE:
    status=RUNNING AND cancel_requested=false AND owner_token=7
Then worker UPDATE count=0
And final operation = CANCELLED after cleanup
And no quote/business effect committed
```

### Commit-Wins

```text
Given operation O status=RUNNING, owner_token=7
When worker creates quote + UPDATEs operation=COMPLETED in one DB TX
And COMMIT succeeds
Then later cancellation cannot alter status=COMPLETED
And GET /operations/O returns the committed quote
And if the user truly wants to undo the quote, issue a compensating command
```

### Key Concurrency Check

Never write:

```java
if (!operation.isCancelled()) {
    repository.saveCompleted(operation);
}
```

Thread A reading and Thread B cancelling can interleave between those two statements. Put the check and update into an **atomic DB transaction / conditional `UPDATE`** or optimistic lock, using the affected-row count as the oracle. For side effects in **another database**, a conditional update on the operations table does not create cross-DB atomicity—use outbox, saga, or reconciliation.

### Duplicate Cancel Commands

Two clients cancel O simultaneously. One updates `CANCEL_REQUESTED`; the second observes that state and returns a compatible/idempotent response without triggering two external refunds. Assert counts of business cancel events, cleanup jobs, and final state—never treat `202` from both calls as proof cleanup finished cleanly.

## 23. Scenarios Where Tasks Are Uncooperative

Some dependencies do not cancel cleanly:

- Blocking JDBC drivers waiting on network sockets may ignore interrupts.
- HTTP clients configured without response timeouts.
- Native/compression libraries running CPU loops without checking interrupts.
- S3 multipart SDKs with in-flight queued requests.
- Kafka send futures cancelled by the caller while the producer still transmits the record.

In these cases, a cancellation signal is a **wish**, not an instant guarantee. Safeguards:

1. Configure hard timeouts on I/O clients and DBs.
2. Enforce bounded thread/connection pools, queues, and admission control.
3. Keep non-cancellable external operations outside long DB transactions.
4. Check cancellation signals per chunk/batch on heavy CPU tasks.
5. Maintain durable states/leases so uncooperative tasks expire past deadlines; enforce fencing tokens before commit.
6. Reconcile external side effects that may have occurred rather than guessing.

**Anti-pattern:** calling `future.cancel(true)`, asserting `future.isCancelled()`, and immediately letting another worker retry the same payment. The first task may still be running; two attempts double-charge. Enforce idempotency/leases/fencing at real boundaries.

### How to Test a Task Ignoring Interrupts

Write a test-only worker with a latch loop:

```text
Worker receives Future
  enters blocking operation ignoring interrupt
JUnit future.cancel(true) → isCancelled=true
Worker has NOT yet signaled terminal completion
JUnit triggers release signal
Worker finally closes resource, completes
```

Include a `workerFinished` latch and assert **before releasing** that it has not completed, proving the cancelled handle differs from actual completion. Never write infinite loops in CI; put timeouts on every latch and always release in `finally`.

## 24. Timeout/Cancel Failures and HTTP API Response Mapping

| Scenario | Observable Response | More Important Business Oracle |
|---|---|---|
| Validation fails before work | 400/422 per contract | Zero side effects created |
| Server deadline expires while socket open | 503/504/408 or domain error per design | Worker eventually stops or transitions to pending/recovery |
| Client disconnects before response | **No response reaches client** | Server cleanup, DB state per policy |
| Async request times out before result set | Framework/handler returns error if socket open | Work handle cooperatively cancelled; task terminal |
| Outbound GET timeout | Server returns controlled error/degraded result | Connections/workers not held forever |
| Outbound POST timeout | May be 502/503 or 202 UNKNOWN per contract | Provider effect may exist; idempotency/reconcile |
| DB committed, response lost | Client sees network error | Query by operation/idempotency key returns committed result |
| Cancel command accepted | 202 or current state response | Do not assume terminal `CANCELLED` yet |
| Cancel after operation completed | 200/409/state-specific | Never overwrite COMMITTED result with CANCELLED |
| Long job cancelled cleanly | 200 operation status / terminal event | Checkpoints, cleanup, partial commits follow policy |

**Never standardize `499` as a status sent by your application.** Once the client closes the stream, no transport remains for the server to reply. The server can only emit events/metrics and free resources upon detection; clients query business outcomes via state/lookup endpoints.

### Securing Cancel Endpoints

`POST /operations/{id}/cancel` must verify **principal, tenant, and permissions on the operation** before mutating state. Never let User A cancel Tenant B's job merely by guessing a UUID. Enforce object-level authorization even when cancel "just sets a flag"—that flag can cause denial of service against other customers. For payments/refunds, cancel permissions may also differ from read-status permissions.

## 25. Boundary-Based Failure/Cancellation Test Matrix

| ID | Given | Action / Fault | Oracle |
|---|---|---|---|
| `CANCEL-01` | Compute not yet started | Cancel signal before start | Zero new I/O or DB tasks |
| `CANCEL-02` | Active CPU loop | Cancel mid-batch | Worker stops at checkpoint, cleans up |
| `CANCEL-03` | Tx ran INSERT, uncommitted | Cancel token after INSERT | Rollback, row absent |
| `CANCEL-04` | PostgreSQL committed READY | Client cancels post-commit | Row persists, lookup returns result |
| `CANCEL-05` | JDBC lock wait | Statement timeout/cancel | Tx B rolls back, lock/pool released |
| `CANCEL-06` | MVC sync request awaiting HTTP | Client closes socket | Never assume task stopped; deadlines/metrics accurate |
| `CANCEL-07` | MVC `DeferredResult` in progress | Async timeout | `onTimeout` fires, worker terminal |
| `CANCEL-08` | MVC async succeeds | `onCompletion` | No bogus `client_cancel` metric |
| `CANCEL-09` | `StreamingResponseBody` writing | `OutputStream` `IOException` | Source `InputStream` closed |
| `CANCEL-10` | HTTP GET stream over TCP | Client reads partially then closes | Callback terminal, close/pool recovers |
| `CANCEL-11` | Active Reactor publisher | `StepVerifier.thenCancel` | `doFinally(CANCEL)`, cleanup hook |
| `CANCEL-12` | Reactor + blocking JDBC | Subscriber cancels | Never claim JDBC rolled back unless verified |
| `CANCEL-13` | Slow downstream HTTP GET | Client adapter timeout | Bounded deadline, HTTP connection released |
| `CANCEL-14` | Provider POST committed | Response lost | `logicalEffects=1` with same idempotency key |
| `CANCEL-15` | Provider POST unknown outcome | No idempotency available | No blind retry; status UNKNOWN |
| `CANCEL-16` | Operation RUNNING | Cancel-wins race | CANCELLED after cleanup, no DB effect |
| `CANCEL-17` | Operation READY/COMPLETED | Commit-wins race | COMMIT preserved, cancel doesn't undo |
| `CANCEL-18` | Two cancel clients | Same `operationId` | Idempotent terminal result, single cleanup |
| `CANCEL-19` | Two worker owners | Lease expired | Stale worker blocked by fencing |
| `CANCEL-20` | Quote + outbox committed | Client disconnects | Outbox still publishes, consumer idempotent |
| `CANCEL-21` | Kafka consumer processing | Group rebalance / cancel worker | Offset/DB commit accurate; redelivery safe |
| `CANCEL-22` | S3 multipart uploading | Cancel before complete | Abort / lifecycle cleanup |
| `CANCEL-23` | S3 complete, DB not READY | Cancel | Orphaned object/reconciliation accurate |
| `CANCEL-24` | Long report download | Client aborts | Source/connection/executor capacity released |
| `CANCEL-25` | Spring Batch committed chunks | Job stopped | Prior chunks not falsely marked rolled back |
| `CANCEL-26` | HTTP 202 operation enqueued | Browser tab closes | Task continues per durable policy |
| `CANCEL-27` | Cancel endpoint as Tenant A | Cancel Tenant B operation | 403/404, state unchanged |
| `CANCEL-28` | DB transaction cancelled | Retry same `Idempotency-Key` | No duplicate effect |
| `CANCEL-29` | Process killed while RUNNING | Restart | Lease/reclaimer and terminal state consistent |
| `CANCEL-30` | 100 concurrent slow clients | Cancel half | Bounded memory/threads, pools recover |

### Oracles Must Remain Distinct

| Layer | Real Observation | Mistake to Avoid |
|---|---|---|
| Client transport | Socket closed, future cancelled, timeout | Server rollback is **not yet proven** |
| Server task | Latch completed, cancellation checks, active workers | `Future.isDone` does not always prove thread stopped |
| Spring transaction | Committed DB state, rollback, returned connection | Method throwing doesn't prove transaction proxy ran |
| Outbound HTTP | Stub received request, response lost, idempotency key | Timeout does not mean provider never committed |
| PostgreSQL operation | Conditional state transition, fencing token | Java boolean check fails across multiple pods |
| Kafka/outbox | Outbox committed, broker record, consumer effect | Client disconnect does not retract emitted events |
| Storage | S3 parts/object, stream close, leased connections | `finally` won't execute on process kill |
| Metrics | Active tasks, abort reasons, pools, timeout rates | Self-recorded `active=0` doesn't prove handles closed |

**Good tests prove "how far processing reached."** If a fault triggers before entering the service, never cite it to prove post-INSERT rollback. If a cancel signal arrives after COMMIT, never fake `DB row count=0` by deleting rows manually in teardown.

## 26. Organizing JUnit, Spring TestContext, and CI to Prevent Flakiness

Cancellation tests are **timing-sensitive**. Using `Thread.sleep(100)` before closing a socket sometimes catches the server before entering the service and other times after commit—the same test silently measures two different behaviors.

### Four Coordination Rules

1. **Await real boundaries:** use `CountDownLatch` signals fired right after milestones like `INSERT`, HTTP receipt, first flushed stream chunk, or DB `COMMIT`.
2. **One fault per scenario:** cancel at one known point while keeping other dependencies healthy; stack faults only when testing combined resilience.
3. **Bounded timeouts:** put deadlines on every latch, `Future.get`, Awaitility, HTTP call, DB lock, and server task so CI never hangs.
4. **Await terminal work, not just cancel handles:** use completion latches, DB terminal states, and pool counters—never `Future.isCancelled()` alone.

### Sources of Suite Conflicts

| Risk | Cause | Mitigation |
|---|---|---|
| Test A cancels Test B's task | Global `AtomicBoolean`/shared token | Operation-scoped tokens in cleaned maps |
| Latch opens too early | Signaled before SQL commit/target phase | Signal right after statement, document phase |
| Server commits before test cancels | Thread race | Place gate before commit or use conditional DB state |
| Spring TestContext reuses stopped server/container | Static per-class `@Container` + context cache | Align lifecycles, use `@DirtiesContext` when needed |
| PostgreSQL rows linger after test | Worker thread committed outside JUnit rollback | Clean by `operationId` after task completes |
| Hardcoded HTTP ports | Parallel CI runs | `@SpringBootTest(RANDOM_PORT)` / dynamic ports |
| Shared WireMock/HTTP stubs | Scenarios mutate stubs concurrently | Dedicated stub instances or sequential resets |
| JDBC pool exhaustion | Long transactions waiting on latches | Size test pool for observer connections, release in `finally` |
| Tasks keep running past teardown | Uncooperative cancel | Completion probes, executor shutdown, deadlines, no orphans |
| Test always hits immediate timeout | Client timeout shorter than server readiness | Provider-received latch before timeout assertion |
| OS delays disconnect detection | Kernel/socket buffering | Never assert instant `IOException` on all platforms |
| Kafka outbox keeps running | Background publisher out of scope | Disable or await terminal state per scope |
| `active=0` metric hides resource leak | Broken increment/decrement bookkeeping | Track real stream closes, pools, and FDs |
| Over-reliance on wall-clock time | DST, clock skew, slow CI | Monotonic budgets, controllable clock abstractions |
| Tests skipped / 0 cases run | Wrong Maven/Gradle test naming/filters | Check JUnit executed counts and reports |

### `@Transactional` and `@DirtiesContext` Lifecycles

`@Transactional` on a JUnit method creates a **test-managed transaction** on the JUnit thread, whereas HTTP `RANDOM_PORT`, executor workers, and Kafka listeners run on other threads and transactions. Test rollback never undoes their commits. For cancel-before-commit tests, **never annotate the JUnit method `@Transactional`** and query through the same connection—you will create illusions of zero commits or read uncommitted rows. Use distinct operation IDs and JDBC outside the business transaction.

`@DirtiesContext` rebuilds the Spring context when needed, **but does not delete** PostgreSQL data, Kafka offsets, S3 objects, or HTTP provider effects. Perform cleanup by scenario resource ownership, strictly **after workers reach terminal state**.

### Never Place Barriers Under a Locked Connection Pool

If a worker transaction holds a connection and the test observer needs a second connection while Hikari's pool size is 1, the test hangs because **the observer cannot access the DB**, not because cancellation logic failed. Ensure test pools hold at least two connections with clear timeouts; if two transactions wait on row locks, release/roll back in `finally`.

### Choosing Suites by Cost

| Test Suite | Target | Dependencies |
|---|---|---|
| `CancellationSignalTest` | Cooperative cancel/interrupt semantics | Java/JUnit |
| `ReactiveCancellationTest` | `StepVerifier.thenCancel`/resource hooks | Reactor Test |
| `QuoteCancellationPostgresIT` | Pre-commit rollback, commit-wins | PostgreSQL Testcontainers + Spring TX |
| `CancellationDownloadHttpIT` | HTTP disconnect + callback cleanup | Real Spring Boot web server/sockets |
| `DownstreamTimeoutIT` | HTTP deadlines, receipt, lost responses | WireMock/stateful HTTP stub |
| `OperationCancelRaceIT` | DB conditional transitions/fencing | PostgreSQL + two concurrent participants |
| `CancelJdbcLockIT` | Driver/query timeouts/lock release | PostgreSQL + coordinated connections |
| `CancelOutboxKafkaIT` | DB outbox events after client cancel | PostgreSQL + Kafka Testcontainers |
| `CancelMultipartS3IT` | Abort multipart/orphan object cleanup | S3-compatible Testcontainers |
| `CancelProcessRecoveryIT` | Worker kill/restart, lease reclaim | Separate process/container + persistent DB |

**Not every PR needs full-stack E2E**: editing `CancellationSignal` starts with unit tests. Editing DB commit ordering needs `QuoteCancellationPostgresIT`. Editing timeouts/`WebClient` needs real HTTP stubs. Editing background-job cancellation needs durable state/worker tests; never shrink scope just because unit tests are fast.

### Time and Async Testing

In Reactor, `VirtualTimeScheduler` verifies backoff/deadline operators quickly without real I/O. However, virtual time **does not speed up PostgreSQL, sockets, or S3**. For those boundaries, use bounded timeouts and test hooks rather than relying solely on `Thread.sleep`.

## 27. Observing Incidents and Verifying Zero Resource Leaks

A system can return HTTP timeouts cleanly while still leaking 200 JDBC connections or running 1,000 executor tasks to completion. Metrics and logs must separate **cancel requested**, **signal received**, **stopped**, **committed**, and **uncancellable**.

| Metric / Log | Meaning | Pitfall to Avoid |
|---|---|---|
| `requests_cancel_requested_total` | Cancel command/client signal | Never treat as completed cancel count |
| `requests_cancelled_terminal_total` | Operations truly CANCELLED per DB policy | Never include commit-wins here |
| `requests_completed_after_cancel_total` | Client cancelled yet work committed | Not automatically a bug if policy allows |
| `requests_deadline_exceeded_total` | Server-side budget expired | Do not conflate provider read timeout with HTTP disconnect |
| `active_quote_workers` | In-flight computations | Decrement in `finally` and verify terminal tasks |
| `jdbc_pool_active/pending` | Connections stuck in queries/tx | Ensure Hikari metrics are properly enabled |
| `outbound_http_connections_leased` | Pool connections still leased | Depends on HTTP client transport |
| `s3_active_get_streams` | Open object streams | Track close/abort |
| `cancel_to_terminal_duration_seconds` | How long cancel takes to stop/resolve | Never report zero while task is still non-terminal |
| `operation_outcome_unknown_total` | Uncertain external commits | Requires reconciliation/owner |
| `reconciliation_pending_age_seconds` | Age of unresolved unknown operations | Alert per SLA so items don't stay pending forever |
| `outbox_pending_after_disconnect` | Durable work awaiting publish | Never delete just because client socket closed |

Metric names are **suggested instrumentation**; do not assume frameworks export them verbatim. Never put raw tokens, cookies, URLs with secrets, full exception bodies, or arbitrary operation IDs into Prometheus labels (high cardinality and PII risk). Log event/operation IDs in access-controlled retention stores, distinguishing `cancel_requested`, `abort_observed`, `rollback`, `commit`, and `cleanup_finished`.

### Suggested Debug Timeline

```text
T0  operation O accepted; idempotency key K
T1  worker started; owner token 17
T2  downstream pricing request received
T3  DB transaction begins
T4  DB INSERT quote O
T5  client disconnect observed? (maybe no)
T6  server deadline cancel requested
T7  worker cancellation check
T8  ROLLBACK (or COMMIT if already crossed point)
T9  worker finally closes resources
T10 terminal state persisted
T11 outstanding connections/pool tasks back to baseline
```

When a test fails, ask first **whether the fault hit before or after T4/T8**, rather than "why did my status assertion fail." If the cancel signal wasn't observed until after the worker committed, a commit-wins outcome may actually be the right behavior.

### Two Levels of Leak Detection

1. **Functional:** `TrackingInputStream.close` invoked, executor task finished, callbacks no longer in flight. Fast and deterministic.
2. **System-level:** across repeated cancellations/slow clients, open FDs, S3 HTTP pools, and JDBC active connections settle to baseline and new requests succeed. Suited for dedicated Testcontainers/load CI jobs.

Never rely on `System.gc()` hoping finalizers close resources; cancellation resource lifecycles require deterministic cleanup. On process kills, `finally` never runs—verify lease expiry, orphan scanners, and restart recovery tests.

## 28. Common Anti-Patterns and Fixes

| Anti-Pattern | Why It Is Wrong | Better Approach |
|---|---|---|
| "Client closed ⇒ DB rolled back" | HTTP transport doesn't control all transactions | Server deadlines/cooperative cancel pre-commit, outcome lookup post-commit |
| `future.cancel(true)` ⇒ task stopped | Interrupts may be ignored | Completion probes/cancel tokens + I/O timeouts |
| `CompletableFuture.cancel` ⇒ socket closed | Future state rarely propagates to I/O | Cancel transport via client API, release responses |
| `Thread.stop()` to abort | Corrupts invariants and locks | Cooperative cancel, timeouts, durable state |
| `catch(Exception) { return success; }` | Swallows errors, commits bad state | Classify exceptions, roll back/FAILED |
| Abort response stream then return JSON 500 | Headers committed/socket closed | Clean up/log; client queries/retries separately |
| `@Transactional` spanning long network I/O | Pins DB connections and locks | Persist durable intent, keep DB tx short |
| Call payment then roll back PostgreSQL | Remote side effects don't roll back | Provider idempotency/reconciliation |
| Delete outbox on client disconnect | Committed events are durable work | Publish per outbox policy; model cancel as new command |
| Treating `onCompletion` as "client cancelled" | Runs on success and error too | Separate timeout, error, explicit cancel, and normal completion |
| `StepVerifier.thenCancel` ⇒ TCP abort tested | Tests subscription only | Add real HTTP socket tests |
| Mock DB throws timeout ⇒ query cancel tested | Bypasses driver, locks, transactions | Real PostgreSQL + statement timeouts + connections |
| Test sleeps `Thread.sleep(50)` then cancels | Unknown which milestone task reached | Latches right after target phase |
| Global cancel boolean | Cancels unrelated requests | Operation-ID/owner-scoped tokens |
| Unauthenticated cancel endpoint | Lets attackers cancel other tenants' jobs | Object-level tenant authorization |
| Teardown deletes rows before worker stops | Late writes cause leaks/flakiness | Await terminal state before cleanup |
| Infinite waits for test stability | CI hangs on failures | Bounded timeouts, release in `finally` |
| Treating `499` as an HTTP server response | Non-standard, proxy log convention only | Observe transport + server state; don't assert 499 |

### Review Question Before Claiming "Cancellation Tested"

Have you proven **whether work started**, **how far the signal reached**, **whether the transaction committed**, **what the external provider may have done**, **whether connections/streams closed**, and **whether terminal state can be queried**? If not, naming a test `cancelWorks` overstates the evidence.

## 29. Guided Exercises with Reference Answers

**Context:** A quoting and reporting system exposes `POST /api/quotes`, `GET /api/reports/{id}/download`, an external pricing provider, PostgreSQL metadata, and a transactional outbox. Long tasks run on background workers with `operationId` and a cancel endpoint. Every exercise requires naming which boundaries ran for real and which concrete evidence backs the conclusion.

### Exercise 1 — Classify Five Cancellation Requests

Given:

1. User clicks Stop in the UI; the client invokes `AbortController.abort()`.
2. Reverse proxy reports `504 Gateway Timeout`.
3. User calls `POST /operations/O/cancel` and gets success.
4. Test calls `CompletableFuture.cancel(true)`.
5. `StepVerifier` calls `thenCancel()`.

Which ones **guarantee** a PostgreSQL transaction rollback?

**Reference answer:** None automatically guarantee rollback without knowing the transaction boundary and how the server receives/applies cancellation. (3) persists a durable cancel intent, yet the worker may not have terminated yet. (4) may only flip the Future state; (5) cancels the reactive subscription in the test pipeline; (1)–(2) are transport/UI signals.

### Exercise 2 — Cancel Before and After PostgreSQL Commit

Using `QuoteTransactionService` and `ControlledCommitGate` from section 18:

- **Case A:** Set the cancel signal while the quote `INSERT` sits inside an uncommitted DB transaction, then open the gate. Verify row count=0 from another JDBC connection after task termination.
- **Case B:** Open the gate so the transaction commits, await `future.get`, then cancel. Verify row count=1 and status `READY`.
- **Case C:** Throw `RuntimeException` after `INSERT` and before commit; verify rollback.
- **Case D:** Throw an exception **after the service returned/committed** and explain why the earlier transaction is not undone.

**Reference answer:** For A/C, Spring AOP transactions must run through the proxy and unchecked exceptions must escape the method. For B/D, handle consequences via idempotency, result lookup, or compensating commands rather than tampering with the DB to fake cancellation success.

### Exercise 3 — A `Future.cancel(true)` Test That Can Turn False Green

Write a test-only task:

```java
var entered = new CountDownLatch(1);
var allowFinish = new CountDownLatch(1);
var workerFinished = new CountDownLatch(1);

Future<?> task = pool.submit(() -> {
    entered.countDown();
    try {
        boolean done = false;
        while (!done) {
            try {
                allowFinish.await();
                done = true;
            } catch (InterruptedException ignored) {
                // Intentionally simulate an uncooperative library.
            }
        }
    } finally {
        workerFinished.countDown();
    }
});
```

Task: wait for `entered`, then call `task.cancel(true)`. Immediately afterward `task.isCancelled()` may be true while `workerFinished` has not fired yet. Put `allowFinish.countDown()` in JUnit's `finally` so nothing hangs. Then build a proper version using `CancellationSignal.check` and a deadline.

**Reference answer:** Task handle state is not proof that computation stopped. Tests demonstrating uncooperative interrupt handling must still use `await(timeout)` on every latch and shut down pools in `finally`—never infinite loops.

### Exercise 4 — Closing an HTTP Stream Mid-Transfer

Run the app on `RANDOM_PORT`, GET a long report:

1. Server callback opens `TrackingInputStream`, sends the first chunk, and fires `firstChunkSent`.
2. Client uses `BodyHandlers.ofInputStream()`, reads 4 KiB, and closes the response body.
3. Open the gate for the server to continue writing and await `callbackFinished` with a timeout.
4. Assert `TrackingInputStream.close` was called and active streams returned to baseline.
5. Issue a fresh GET confirming the server/connection pool remains usable.

**Reference answer:** Do not demand immediate `Broken pipe` across every OS due to socket buffering. Rely on signal/terminal/resource oracles, distinguishing **client closed** from **server detected and cleaned up**. `MockMvc` cannot substitute for this socket test.

### Exercise 5 — Reactor Cancel with a Blocking Source

Create a `Flux` via `Flux.create` with `sink.onCancel(...)` and `onDispose(...)`; test with `StepVerifier.thenCancel()`.

- Assert both cancel and dispose hooks.
- Swap the source for `Mono.fromCallable(() -> blockingJdbcQuery())` on `boundedElastic`.
- Explain why subscription cancellation **does not prove** the blocking JDBC query stopped or the transaction rolled back.
- Add a PostgreSQL `statement_timeout`/driver test to verify real database resource handling.

**Reference answer:** Reactor exposes observable cancellation signals, yet underlying sources may ignore cancellation. When handling pooled `DataBuffer`s, ensure release/`usingWhen` runs on both cancel and error.

### Exercise 6 — Deadline Propagation Across Three Layers

Incoming budget 1,500 ms; pricing HTTP expected 500 ms, fraud-check API 800 ms, database transaction expected 400 ms.

Tasks:

1. Never sum three independent timeouts while ignoring elapsed time.
2. Sequentially, 500+800+400=1,700 ms already exceeds 1,500 ms before overhead: choose fail, degrade, or durable async operation.
3. If pricing already took 700 ms, never grant fraud-check 800 ms **and** DB 400 ms fresh.
4. Align server deadlines, outbound client timeouts, and DB query timeouts.
5. For a mutating POST that reached the provider, an expired deadline cannot be treated as `effect=0`.

**Reference answer:** Pass **remaining budget**, applying per-downstream ceilings and an overall deadline. Avoid false positives from mocking a service to throw `TimeoutException` before any HTTP call and claiming connection release was tested.

### Exercise 7 — Provider Committed, Response Lost

Using `StatefulReserveStub` from section 21:

- Send POST with `Idempotency-Key=K`.
- Await `providerCommitted` latch.
- Hold the response until the client hits read timeout.
- Assert the effect store contains one entry for K.
- Resend with **the same K**, asserting `logicalEffects` stays 1.
- Switch to `K2` to prove two distinct operation keys create two logical effects.

**Reference answer:** The test verifies the app preserves idempotency keys across retries, not that the production provider implements deduplication. Where providers lack idempotency/status lookups, use `UNKNOWN` and manual reconciliation.

### Exercise 8 — Cancel/Commit Race in the Database

Create operation O in `RUNNING` state with `owner_token=17`:

1. Cancel transaction sets `cancel_requested=true` first; worker's conditional update to `COMPLETED` must return 0 rows.
2. Worker commits `COMPLETED` first; a later cancel must not change terminal state.
3. Two concurrent cancel requests must be idempotent.
4. Stale worker `owner_token=16` must fail to commit regardless of cancel state.
5. Use SQL affected-row counts and committed DB state as oracles, not single-JVM `synchronized` blocks.

**Reference answer:** Conditional `UPDATE`/row locks/optimistic versions must guard the **linearization point**; an in-service boolean works only for a single worker, not multi-pod clusters.

### Exercise 9 — Cancellation After Outbox Commit

Orders/Quotes service committed quote + `QuoteReady` outbox row in PostgreSQL, then the client closes the tab before receiving the HTTP response.

Answer:

- Should the outbox event be deleted? (**No**, unless a formal compensating business cancel transaction applies.)
- Should the client repeat the whole POST or query by `Idempotency-Key`? (Prefer result lookup or idempotent retry.)
- What if the Kafka publisher emits E twice after a crash? (Consumer deduplicates via inbox/business invariant.)
- What if the user wants to cancel the completed quote? (Issue a compensating command with its own state/outbox.)
- Does an HTTP timeout confirm whether Kafka processed the event? (**No**.)

**Reference answer:** Client transport and durable business workflows are separate boundaries; committed transactions do not vanish when callers stop waiting.

### Exercise 10 — Cancelled S3 Upload/Download

For large objects:

- Upload with `uploadId` at part 3, client cancels: call `AbortMultipartUpload` best-effort and maintain orphan cleanup/lifecycle rules for process kills.
- `CompleteMultipartUpload` succeeds yet response is lost: query `HeadObject`/version/metadata rather than blindly uploading a second object.
- GET from S3 streamed to client, client aborts: close or abort `ResponseInputStream` per SDK and confirm pool recovery.
- Reusing one object key across versions A/B: Range resumes require version validators to prevent byte corruption.

**Reference answer:** HTTP cancellation does not roll back object storage; S3 multipart sessions and PostgreSQL metadata maintain separate commit states.

### Exercise 11 — 10-Minute Job, User Closes Tab

API returns `202 Accepted` and `operationId=O` while a background worker executes.

Tasks:

1. Define `GET /operations/O` returning status, progress, and result.
2. Define `POST /operations/O/cancel` with tenant authorization.
3. When cancelled, the worker checks DB state, stops at a safe point, and records `CANCELLED` only after cleanup completes.
4. For committed chunks, distinguish non-rolled-back progress and compensation/restart strategies.
5. For worker crashes while `RUNNING`, design lease expiry/reclaim so jobs don't stick forever.

**Reference answer:** Closing a browser tab **is not** a cancellation command for durable work. Letting the worker finish can be completely valid per policy. Explicit cancel endpoints require observable terminal states rather than just `future.cancel(true)` on one pod.

### Exercise 12 — Measuring Resource Pool Recovery

Configure a small PostgreSQL Hikari pool, small outbound HTTP pool, and 12 clients calling a slow endpoint. After 6 clients cancel:

- Wait for all 6 worker callbacks to reach terminal or explicit `UNKNOWN` state.
- JDBC active count returns to normal once transactions finish.
- HTTP response bodies are consumed/closed/disposed.
- Send 2 fresh requests; both complete within deadline.
- If 6 valid workers are legitimately still running per policy, report that **instead of forcing `activeCount=0`**.

**Reference answer:** No single metric proves leak-freedom. Combine terminal task probes, real resource close tracking, pool metrics, and post-cancellation requests.

### Exercise 13 — Writing a Verification Scope Report

Complete the template:

```text
Requirement: CANCEL-TRANSACTION-008
Test: QuoteCancellationPostgresIT.cancelBeforeCommitRollsBack...
Real:
  Spring transaction interceptor, JdbcTemplate, PostgreSQL Testcontainers,
  two application/test threads and committed DB queries
Test-only:
  ControlledCommitGate after INSERT, CancellationSignal
Stimulus:
  Signal cancel while transaction is paused before commit
Evidence:
  Reached gate, uncommitted row invisible, CancellationException
  escaped Spring service proxy, committed row count = 0
Excluded:
  HTTP socket disconnect, provider HTTP cancel, Kafka, process kill,
  S3, network DB query cancellation
Residual:
  Race with DB commit outside controlled gate,
  multi-pod fencing, downstream provider uncertain outcome
```

**Pass Criteria:** Reviewers clearly see the test measures **cooperative cancellation + rollback**, not transport disconnect or externally committed side effects. Calling `Future.cancel(true)` and seeing `isCancelled=true` never replaces committed-state oracles.

### Lab Acceptance Matrix

| Topic | Required Evidence |
|---|---|
| Taxonomy | Transport cancel, deadlines, explicit cancel, and durable cancel separated |
| Before commit | Transaction rolls back and committed DB row count=0 |
| After commit | Result persists; lookup/idempotency works |
| Thread/future | Task completion verified separately from `Future.isCancelled` |
| Reactive | Cancel signal/cleanup hooks verified without claiming driver rollback |
| HTTP | Real sockets, partial read/close, terminal callback/resource recovery |
| Downstream | Provider received request before timeout; logical effect/idempotency checked |
| Cluster | Conditional DB transitions, owner fencing, cancel/commit race |
| Background | Durable state, cancel request, cleanup/recovery |
| CI | Dynamic ports, bounded latches, owner-scoped cleanup |

## 30. Checklist Before Marking a Request Cancellation Test as PASS

- [ ] Clearly distinguished client disconnect, client timeout, server deadline, user cancel command, and future/reactive cancellation.
- [ ] Explicitly defined "successful cancellation" for the **business operation**, not just sockets or Futures.
- [ ] Pre-commit vs. post-commit policies documented in acceptance criteria.
- [ ] Never assumed closing a browser tab interrupts the server worker or rolls back PostgreSQL.
- [ ] Never asserted HTTP 499 as a standard response sent by Spring Boot.
- [ ] Once streaming begins, did not expect the server to switch to an error JSON.
- [ ] Deadlines track overall budget/remaining time without multiplying across retries.
- [ ] Every outbound call has appropriate connect/read/acquire/overall timeouts.
- [ ] Cancellation signals pass per request/operation ID rather than via global flags.
- [ ] Long CPU tasks check signal/interrupt flags at safe points with bounded latency.
- [ ] `Thread.interrupt` is not substituted for business rollback or transaction checks.
- [ ] `Future.cancel(true)` is verified separately from actual task termination.
- [ ] `CompletableFuture.cancel` is not assumed to guarantee interrupts or closed sockets.
- [ ] Spring MVC `DeferredResult` timeout/error/completion callbacks follow real semantics.
- [ ] `onCompletion` is never counted automatically as client cancellation.
- [ ] MVC streaming opens sources inside the callback and closes via `try-with-resources` on error.
- [ ] Container-owned servlet output streams are not closed improperly.
- [ ] Reactor `StepVerifier.thenCancel` is reported strictly as subscription cancellation.
- [ ] Reactor/WebFlux resources release across complete, error, and cancel paths.
- [ ] Blocking JDBC/HTTP inside reactive chains is not treated as automatically cancellable.
- [ ] `@Transactional` services run through Spring proxies against real DataSources/transaction managers.
- [ ] Rollback tests read committed DB state from an independent connection/transaction.
- [ ] JUnit methods are not `@Transactional` hiding commits on separate threads.
- [ ] Tests cover both cancel **before** DB COMMIT and cancel **after** DB COMMIT.
- [ ] Concurrent cancel vs. commit uses conditional DB updates, locks, versions, or fencing.
- [ ] Repeated cancel commands are idempotent and enforce tenant/owner authorization.
- [ ] Stale workers cannot commit terminal state once lease/owner tokens expire.
- [ ] Committed business rows/outbox entries are never deleted just because the client response dropped.
- [ ] Mutating HTTP POSTs use idempotency keys or reconciliation when provider outcome is unknown.
- [ ] Provider timeout tests distinguish requests never reaching the server from provider commit + lost response.
- [ ] WireMock/stateful stubs are explicitly documented as test doubles, not live providers.
- [ ] Kafka outbox/consumer acks are not inferred from HTTP sockets; broker boundaries are tested separately.
- [ ] S3 multipart cancellation includes abort/lifecycle cleanup rather than assuming process kill runs `finally`.
- [ ] Long background jobs expose durable status/leases and cancel endpoints where required.
- [ ] Cancelling Spring Batch jobs does not assume committed chunks roll back.
- [ ] Never used `Thread.stop` or `catch(Exception)` returning success to "cancel" work.
- [ ] Resource closure and connection pool recovery verified across success, timeout, cancel, and failure.
- [ ] Never cited `active=0` alone as proof real files, sockets, or connections closed.
- [ ] HTTP cancel tests use `RANDOM_PORT`/real sockets when claiming to test TCP disconnects.
- [ ] Clients read partial responses and close streams while servers verify completion/cleanup independently.
- [ ] Never asserted instantaneous `Broken pipe` across all OSes/Servlet containers.
- [ ] Fault injection uses latches at **exact phases** instead of `Thread.sleep` guesses.
- [ ] All latches, Futures, DB locks, and HTTP calls in tests have bounded timeouts.
- [ ] `finally` always releases gates, closes clients, and shuts down executors before DB cleanup.
- [ ] Test fixtures use unique operation IDs without deleting other suites' state.
- [ ] Spring TestContext never retains DataSources/proxies to stopped containers.
- [ ] DB rows are not deleted while workers might still execute late writes after cancellation.
- [ ] JUnit reports confirm test methods executed rather than skipping or running 0 tests.
- [ ] Final report states **proven** boundaries and residual risks for process kills, networks, providers, Kafka, and storage.

## 31. Summary

**Testing request cancellation before work completes** requires separating three questions: **is the client still waiting**, **has server work actually stopped**, and **how far have side effects committed**. A closed HTTP socket, a cancelled `Future`, or a Reactor `CANCEL` signal operates at **a single layer**. None of them automatically rolls back transactions, external HTTP providers, Kafka publishers, or S3 uploads.

For uncommitted operations, enforce cooperative cancellation, deadlines, and crisp transaction boundaries, verifying with JUnit, Spring TestContext, and PostgreSQL Testcontainers: fault **after INSERT and before COMMIT**, let the exception traverse the transaction interceptor, and confirm zero committed rows. For committed operations, rely on operation status, idempotency keys, outboxes, and/or compensation. For HTTP streaming, test real socket closes and assert source/connection/task release; for downstream POSTs, test **provider succeeded but response lost** rather than treating timeouts as zero side effects.

In CI, pick **one latch-controllable failure boundary per scenario**, apply bounded deadlines, isolated fixtures, and terminal-state oracles. Progress logically from Java cancellation token tests → Spring/PostgreSQL rollback/commit tests → HTTP socket cancellation + stateful outbound stubs → durable operations/cluster/fencing → Kafka/S3/process recovery where warranted. Never label a future-cancellation unit test "exactly-once distributed cancellation."

**Self-Assessment Questions:** If a user closes the tab right after a quote commits, does the result vanish? If `future.cancel(true)` returns true while the thread ignores interrupts, did the worker stop? If a payment provider committed before the TCP response dropped, does the retry preserve the same idempotency key? If a worker receives cancel right after finishing an external side effect, should the state become `CANCELLED` or `UNKNOWN`/`COMPLETED` per policy? Trustworthy tests answer with **real observed timelines, commit points, terminal states, and resource cleanup**—not just status codes or exceptions.
