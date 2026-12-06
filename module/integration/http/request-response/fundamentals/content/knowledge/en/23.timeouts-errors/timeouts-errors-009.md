# Cancelling Client Waiting vs. Actual Server Processing State

A user clicks **"Cancel"** after the application sent `POST /orders`. JavaScript calls `AbortController.abort()`, or a Java client cancels a `CompletableFuture`. The UI immediately stops spinning. Yet on the server side, the order may **still be getting created**, or may even already have **committed to the database** before the connection-close signal arrived. Cancelling **waiting for a result** and cancelling **business work** are two different actions.

The lesson **"Cancelling Client Waiting vs. Actual Server Processing State"** belongs to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Building on the HTTP request–response journey across URL, method, status, headers, body, protocol versions, proxies, and timeouts, we will examine **client-side cancellation**, transport-level signals, how servers detect/stop work, points where commits may already have occurred, and how to test using Java, JavaScript, and `curl`.

## 1. Three Levels of "Cancel" Must Be Distinguished

In a multi-tier system, the phrase **"the request was cancelled"** can carry three meanings:

1. **Stop waiting on caller side (*stop waiting*):** the caller no longer wants or cannot keep waiting for the result. A promise rejects, a thread exits a wait, or the UI closes a spinner.
2. **Cancel network exchange (*cancel exchange/stream*):** the client closes a socket, sends an HTTP/2 stream reset, or sends a QUIC stream cancellation. Libraries do not necessarily guarantee this signal reaches every hop.
3. **Cancel business operation (*cancel business operation*):** the server stops processing, rolls back uncommitted transactions, halts downstream calls, or executes compensating actions per contract.

**Level 1 does not guarantee level 2; level 2 does not guarantee level 3.**

| Level | Initiated by | What can be observed? | What must not be inferred |
|---|---|---|---|
| Stop waiting | Browser/HTTP client/caller | `AbortError`, `TimeoutError`, `CancellationException`, local deadline | Server definitely stopped |
| Cancel transport/stream | HTTP library/OS/proxy | Connection close, reset, HTTP/2 `RST_STREAM`, QUIC reset/stop | Database transaction rolled back |
| Cancel business operation | Application/service/worker | `CANCELLING`, `CANCELLED`, task interrupt, DB cancel, compensation | All external side effects were reversed |

A server may **not immediately detect** that the caller stopped waiting if it is not reading/writing further on the connection or the framework does not propagate signals into the handler.

## 2. Timeline: Client Stops Waiting, Server May Still Commit

Consider creating an order:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Orders Service
    participant D as Database
    C->>G: POST /orders (operation K)
    G->>S: POST /orders (operation K)
    S->>D: INSERT order
    Note over C: User clicks Cancel
    C--xG: Abort waiting for response
    D-->>S: COMMIT succeeds
    Note over S: May not yet know client stopped waiting
    S-->>G: 201 Created
    Note over G: Client may no longer be there to receive response
    Note over C: Business state remains UNKNOWN until queried
```

Illustrative timeline:

```text
t=0 ms       Client sends POST with operation ID K
t=100 ms     Gateway forwards request to Orders
t=220 ms     Orders starts transaction
t=400 ms     User closes screen, client aborts
t=500 ms     DB COMMIT
t=700 ms     Orders builds HTTP 201, yet reply path is closed
t=750 ms     Server log may record an error writing response
```

At `t=400 ms`, the caller only knows **it stopped waiting**. After `t=500 ms`, the order may legitimately be created. A `Broken pipe` error when the server writes the response at `t=750 ms` does not prove the transaction failed; it can actually be a **consequence** of the client cancelling earlier.

### One UI Action Has Many Possible Outcomes

| Moment of cancellation | What may happen on the backend |
|---|---|
| Before request leaves client | Attempt may not have reached server |
| After proxy receives, before reaching backend | Proxy may cancel forwarding or may still have forwarded |
| During body upload | Backend may have received partial data; streaming apps may process early |
| While handler runs | Handler may continue, or cancellation may be delivered |
| After transaction commits | Side effect already occurred; cancelling response does not roll back |
| While writing response | Status/body may truncate; server may log I/O error |

Therefore a UI message saying **"Request cancelled"** must be interpreted accurately: it may only mean **"Stopped waiting for result"**, not **"Order definitely does not exist."**

## 3. User Cancel, Deadline Expiry, and Network Loss Are Different

Different causes can all make the client stop waiting, yet their nature differs:

- **User cancel:** user clicks a button, leaves the page, closes a modal, or a newer action supersedes an older one.
- **Caller deadline:** workflow's 3-second budget expires due to DNS/TLS, queuing, server wait, or body read.
- **Read/idle timeout:** no read progress within the allowed window.
- **Network failure:** dropped connectivity, TCP reset, HTTP/2/QUIC stream failure.
- **App lifecycle:** tab navigates away, process terminates, mobile app backgrounds, or process crashes.
- **HTTP error response:** server/gateway returned a status like `408`, `502`, `503`, `504`; this is **not automatically a local abort**.

| Signal | Mandatory HTTP status? | Can backend continue? |
|---|---|---|
| `AbortController.abort()` | No | Yes |
| `AbortSignal.timeout()` | No | Yes |
| Java `HttpTimeoutException` | No | Yes |
| HTTP client connection reset | Not necessarily | Yes |
| Received HTTP `504` from gateway | Yes, if response reaches client | Yes |
| Received HTTP `408` from server | Yes, if response reaches client | Depends on stage and handler |
| Received `202 Accepted` | Yes | **Normally designed to keep processing** |
| Received `200` then body cut off | Status seen, body incomplete | Business logic may have finished |

**Do not assign HTTP `499`/`504` to an `AbortError`.** `499` is a non-standard log code common in NGINX for some client-closed connection cases; it is not an HTTP status defined by RFC 9110.

## 4. Cancellation at Different Points of Request–Response

A request passes through many stages:

```text
start operation
  │
  ├─ DNS lookup / wait for connection pool
  ├─ TCP/QUIC establishment and TLS
  ├─ send headers
  ├─ send request body (possibly streaming)
  ├─ server/gateway processing
  ├─ receive response status/headers
  ├─ read response body
  ├─ decode/parse/validate
  └─ use result
```

Cancelling at each point carries different implications:

**Before sending the request:** may only cancel DNS/connect or pool wait. However, if a library/gateway performs hidden retries, do not assume "no attempt was ever sent" without observation.

**During upload:** server may have received part of the body. For APIs requiring the whole body and only committing side effects after validation, risk is lower. For **streaming processing**, part of the body may already have been acted upon before the connection closed.

**Request fully sent, no response yet:** classic **ambiguous outcome** zone. The server may not have started, may be running, may have committed, or the response may be lost.

**Headers already received:** client may know the status, while the body still needs downloading. `201 Created` paired with a truncated body does not make a new `POST` safe.

**After reading the full body:** client has a complete response per HTTP framing, yet may still need to parse JSON, validate schemas, and check business state (e.g., `202 Accepted` has not finished the job).

## 5. JavaScript: How Does `AbortController` Cancel a `fetch`?

The Fetch API uses `AbortSignal` to convey cancellation intent:

```javascript
const controller = new AbortController();

const request = fetch("/api/reports/42", {
  method: "GET",
  signal: controller.signal
});

// User no longer wants to wait:
controller.abort();

try {
  const response = await request;
  console.log(response.status);
} catch (error) {
  console.log("Request aborted or failed:", error.name);
}
```

Once the signal aborts, Fetch can reject and stop consuming that request/response. However, **there is no guarantee** the server received and acted on the abort signal before committing.

### Aborting After `fetch()` Already Resolved

`fetch()` normally resolves `Response` once response headers are ready; the body may still be downloading. Aborting the signal afterward can fail body reading:

```javascript
const controller = new AbortController();

const response = await fetch("/api/export", {
  signal: controller.signal
});

console.log("Headers received:", response.status);

// Body is still downloading, user clicks Cancel:
controller.abort(new Error("user cancelled download"));

try {
  await response.arrayBuffer();
} catch (error) {
  console.log("Response body not fully read", error);
}
```

In this example, status `200` was already observed **before** the body was aborted. Never mark the file as finished downloading just because `response.ok === true`.

### Automatic Timeout via Signal

```javascript
const signal = AbortSignal.timeout(3000);

const response = await fetch("/api/orders/42", { signal });
if (!response.ok) {
  throw new Error("HTTP " + response.status);
}
const order = await response.json();
```

In supported runtimes, `AbortSignal.timeout(3000)` signals abort upon expiry per platform semantics. This is a **caller-side limit**; it does not emit an HTTP `408` or `504` if no server/gateway returned that status.

Browser timers are not hard real-time schedulers: suspended tabs, busy main threads, or lifecycle events can delay callbacks/aborts per runtime. An abort signal also does not automatically interrupt a synchronous JavaScript loop or CPU work already running outside Fetch.

## 6. Distinguishing User Cancel from Deadlines in JavaScript

When one operation has both a **Cancel button** and a **deadline**, distinguishing the signal source lets you show accurate reasons. In environments supporting `AbortSignal.any()`:

```javascript
async function fetchOrderWithCancel(userSignal) {
  const deadlineSignal = AbortSignal.timeout(3000);
  const combinedSignal = AbortSignal.any([
    userSignal,
    deadlineSignal
  ]);

  try {
    const response = await fetch("/api/orders/42", {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: combinedSignal
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    return response.json();
  } catch (error) {
    if (combinedSignal.aborted) {
      console.log(
        "Caller stopped waiting:",
        combinedSignal.reason
      );
    }
    throw error;
  }
}

const userController = new AbortController();
const promise = fetchOrderWithCancel(
  userController.signal
);

// When user actually clicks the button:
userController.abort(new Error("user pressed cancel"));
```

**Note:** `AbortSignal.any()` is supported in relatively recent environments, not all older browsers/runtimes. You can combine an `AbortController` with listeners for compatibility; remember to clean up listeners/timers afterward.

When aborted, `combinedSignal.reason` helps **distinguish the caller-side cause** if the app sets clear reasons. Still, an independent network error can race concurrently; telemetry/traces remain essential to tell which event happened first.

### When the Application Must Confirm Server Cancellation

If cancelling a **long-running job** rather than merely aborting an HTTP response, `controller.abort()` is **not enough**. The client must call a dedicated **business cancel API** per contract, e.g., `POST /operations/op-874/cancel`, and then follow `GET /operations/op-874` to learn whether the job became `CANCELLED`, is `CANCELLING`, or already `SUCCEEDED`.

## 7. Java HttpClient: Timeouts and Cancelling Futures

Java `java.net.http.HttpClient` (JDK 11+) has two common invocation styles:

- `send(request, bodyHandler)`: synchronous call that blocks the thread; can throw `HttpTimeoutException` or `InterruptedException` per API conditions.
- `sendAsync(request, bodyHandler)`: returns `CompletableFuture<HttpResponse<T>>`; the caller can complete the calling branch via cancellation/timeout.

Java 17 example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class AsyncCancellationClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        CompletableFuture<HttpResponse<byte[]>> exchange =
            client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

        // Illustrates user stopping waiting while request runs.
        Thread.sleep(300);
        boolean cancelled = exchange.cancel(true);
        System.out.println("Future cancel requested=" + cancelled);

        try {
            exchange.join();
        } catch (CancellationException ex) {
            System.out.println(
                "Caller sees local cancellation"
            );
        } catch (CompletionException ex) {
            System.out.println(
                "Request failed: " +
                ex.getCause().getClass().getSimpleName()
            );
        }
    }
}
```

**Points to separate:**

- `exchange.cancel(true)` expresses **cancellation intent in the Java client**. Java HttpClient attempts to cancel the HTTP exchange per JDK semantics; that can close the underlying connection or reset the stream, yet **does not guarantee** the server stops processing immediately.
- `CompletableFuture.cancel(true)` in general does not guarantee interrupting arbitrary backing tasks; its `mayInterruptIfRunning` flag does not behave the same as a `FutureTask` running on a thread you control.
- `HttpRequest.timeout` bounds one request per API; it does not impose an end-to-end deadline across retry chains, parsing, and backend side effects.
- If the exchange completed before `cancel` is called, `cancel` may return `false`; **early completion and cancellation race**.
- `BodyHandlers.ofByteArray()` pulls the body into RAM; large responses need streaming and byte limits.
- If an HTTP/2 connection is reused, cancellation may affect the stream while other requests continue using the same connection; never assume the entire connection is definitely closed.

Hostname `api.example.test` is illustrative, not a live endpoint for uncontrolled testing.

## 8. Java `CompletableFuture.orTimeout` Differs from Cancelling Real Work

A common design flaw:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> {
        // May be calling DB/PSP or doing slow work.
        doBusinessWork();
        return "DONE";
    });

// Complete the future exceptionally if expired:
result.orTimeout(3, TimeUnit.SECONDS);
```

`orTimeout` ensures the caller **stops waiting as before**, yet **offers no guarantee** that `doBusinessWork()` stopped. If it runs blocking I/O or is committing to a DB, completing the future with `TimeoutException` does not automatically roll back the transaction.

Similarly, for wrappers using `Future.get(timeout)`, `get` throwing `TimeoutException` **only means the waiting thread timed out**. The background task may continue running unless stopped via an actually supported cancellation mechanism.

### Two Levels of Cleanup

1. **Caller cleanup:** stop waiting on response, drop references, close response streams if any, release local resources.
2. **Worker/server cleanup:** halt running tasks, cancel downstream calls, roll back when valid, release DB connections, queue slots, and locks.

The second level requires **application code, library APIs, and transaction design**. Never treat a caller-side exception as proof that both levels happened.

## 9. HTTP/1.1: Cancellation Can Close the Connection Without Undoing Side Effects

In HTTP/1.1 over TCP, the client can close the socket or render the connection unusable. The server may observe:

- EOF while **reading** the request body;
- `Connection reset by peer` on read/write;
- `Broken pipe` while **writing** the response;
- A callback/framework client-disconnected event, if supported by the stack.

However, once the server finished reading the request and is **running a DB query without touching the socket**, the client closing the connection does not automatically notify the handler immediately.

### Example of Late Detection

```text
t=0.0s  Server receives complete POST body
t=0.2s  Server starts DB work
t=0.3s  Client closes connection
t=2.0s  DB commits
t=2.1s  Server tries writing response → Broken pipe
```

`Broken pipe` at t=2.1s may be the **first sign the server gets that the caller left**, even though the client closed at t=0.3s.

**Do not assume `Connection: close` or TCP FIN means "abort transaction."** Closing a connection belongs to transport; database transactions follow a different lifecycle.

### Request/Response Buffering at Proxies

If a client sends a POST through a reverse proxy, the proxy may already have buffered **the whole request body**. The client disconnecting **after proxy buffering finishes** does not mean upstream missed the request; the proxy may have forwarded it or still be forwarding it to the backend.

Conversely, with unbuffered streaming requests, a client disconnecting mid-upload can leave the backend with a partial body. Proxies differ in whether they continue upstream after client disconnect, so inspect the **actual configuration**.

## 10. HTTP/2: Cancelling a Stream Does Not Mean Closing the Connection

HTTP/2 multiplexes multiple streams over one TCP/TLS connection:

```text
HTTP/2 Connection
  ├─ Stream 1: GET /products/42    → still reading
  ├─ Stream 3: POST /orders        → caller cancels
  └─ Stream 5: GET /profile        → can continue
```

Cancelling a stream can be signaled via `RST_STREAM` with an appropriate error code depending on sender and cause. The server learns **that stream** is no longer wanted, yet:

- An HTTP/2 stream reset is **not automatically HTTP status `408`, `499`, or `504`**.
- The connection does not necessarily close; sibling streams can keep sharing it.
- The reset signal can arrive after the handler committed or while downstream work still runs.
- HTTP libraries/frameworks may translate resets into exceptions/cancellation events **if supported**; never assume every Java handler gets interrupted.

If `201` response headers arrived before the stream reset mid-body, the client **observed the status but got an incomplete body**. Side effects must be verified via operation ID/idempotency contract, never blindly re-POSTing.

## 11. HTTP/3 and QUIC: `RESET_STREAM`, `STOP_SENDING`, Connection Close

HTTP/3 runs over QUIC/UDP with integrated TLS 1.3, without HTTP/1.1-style TCP FIN/RST.

Signals can include:

- **QUIC `RESET_STREAM`:** stops sending on one stream.
- **QUIC `STOP_SENDING`:** asks the peer to stop sending on one stream.
- **Connection close/idle timeout:** can affect multiple streams.
- **HTTP/3 stream completion:** normal completion per HTTP/3 framing.

Never equate `RESET_STREAM` with HTTP `504`. If a client wants to cancel a response, implementations use the corresponding stream-control signals, yet no rule says "the server must roll back" solely from those frames.

Like HTTP/2, an HTTP/3 connection can carry multiple streams. Cancelling one request does not automatically halt remaining requests. When debugging, log **HTTP version, stream ID if available, cancellation reason, connection state, and deadline** within product telemetry bounds.

## 12. Server Receiving Cancellation Does Not Mean Handler Can Safely Stop

A server might:

1. Not receive or not handle the cancellation signal;
2. Notice the closed connection yet continue because the handler does not check;
3. Try interrupting the task while running code ignores interrupts;
4. Cancel an uncommitted DB query;
5. Already have committed, making "undoing via status reversal" impossible;
6. Be calling an external service lacking a cancellation API;
7. Have queued a job and returned `202`, making the job independent of the initial request.

For **heavy read-only GETs**, proactively halting work saves CPU/DB when the caller leaves. For **side-effecting POST/PUT**, abruptly stopping mid-transaction or mid-event-publish can leave inconsistent state; sometimes it is **better to finish a short critical section and persist the outcome** rather than racing socket closure.

### Three Questions Before Enabling "Cancel on Disconnect"

- Is the currently running work **safe to abort**?
- If stopped at that point, do **transactions, locks, external providers, and events** stay consistent?
- If past the commit point, how does the system **query/reconcile** so the caller learns the outcome?

The right policy varies by route: `GET /search` prioritizes aborting wasted compute; `POST /payments` prioritizes **idempotency and outcome tracking**; `GET /events` (SSE) prioritizes closing the stream and freeing subscriptions.

## 13. Cooperative Cancellation in Server Code

A thread receiving an `interrupt` or a "client gone" callback is only a **signal**. To stop work safely, the server must check the signal at **safe stopping points** and perform controlled cleanup.

Example simple token in Java 17:

```java
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class WorkControl {
    private final AtomicBoolean cancelRequested =
        new AtomicBoolean(false);
    private final long started = System.nanoTime();
    private final long budgetNanos =
        Duration.ofSeconds(5).toNanos();

    void requestCancel() {
        cancelRequested.set(true);
    }

    void checkpoint() {
        long elapsed = System.nanoTime() - started;

        if (cancelRequested.get()
                || Thread.currentThread().isInterrupted()
                || elapsed >= budgetNanos) {
            throw new CancellationException(
                "Work cancelled or deadline exceeded"
            );
        }
    }
}
```

Usage in a splittable task:

```java
WorkControl control = new WorkControl();

// During uncommitted processing phase:
for (var batch : batches) {
    control.checkpoint();
    calculateBatch(batch);
    control.checkpoint();
}

// Once ready to commit:
// transactions and external side effects need their own policy.
// Never treat post-commit checkpoints as automatic rollback.
```

This code is a **structural illustration**; `batches` and `calculateBatch` depend on the application. `AtomicBoolean` allows another source to request cancellation; it **does not automatically wire into network disconnects**. The app must forward signals from the framework/operation manager into `requestCancel()`.

### Stopping Points Must Be Chosen Carefully

- **Before acquiring expensive resources:** check deadline and cancel.
- **Between rollbackable batches:** check and release resources.
- **Before external side effects:** verify state/authorization and idempotency.
- **Inside transactions:** if cancelling, use verified transaction rollback; never drop a thread mid-unsafe-mutation.
- **Past the point of no return:** record/reconcile the committed outcome; never mark `CANCELLED` merely because the token just flipped true.

This code **cannot instantly unblock** a blocking I/O call in JDBC or an HTTP client if the driver lacks cancellation/deadline support. Combine library timeouts, resource close/cancel mechanisms, and concurrency caps.

### Thread Interrupt Does Not Mean Rolled Back

An `InterruptedException` signals a sleeping/waiting task was interrupted, not that a DB transaction or external API rolled back. In Java, when catching `InterruptedException` without propagating it directly, restore the interrupt flag via `Thread.currentThread().interrupt()` and perform contract cleanup.

Never catch `CancellationException` and unconditionally return `"CANCELLED"` if data was already written earlier. **Business state must come from the durable state store**, not from exceptions alone.

## 14. JDBC/Database: Cancelling a Query and Cancelling a Transaction Are Not Identical

A server app may want to halt DB queries when a client stops waiting. JDBC offers features like:

- `Statement.setQueryTimeout(seconds)`: bounds statement execution time per driver semantics.
- `Statement.cancel()`: requests cancelling a running statement, if driver/DB support it.
- Transaction `rollback()`: attempts to undo **uncommitted** changes in the transaction, if transaction state permits.
- Driver/connection/socket timeouts: additional limits at transport level.

**These mechanisms are not equivalent and carry no universal guarantee on exact cancellation timing.** Actual behavior depends on JDBC driver, DBMS, transaction state, and connection lifecycle.

### Transaction Boundary Example

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void updatePendingOrder(
        Connection connection,
        String orderId)
        throws SQLException {

    connection.setAutoCommit(false);
    boolean committed = false;

    try {
        String sql =
            "UPDATE orders SET state = ? WHERE order_id = ?";

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setQueryTimeout(2);
            statement.setString(1, "PROCESSING");
            statement.setString(2, orderId);
            statement.executeUpdate();
        }

        // Checkpoints/cancellation should only decide whether
        // to proceed before calling COMMIT in a cancellable phase.
        connection.commit();
        committed = true;

    } catch (SQLException | RuntimeException error) {
        if (!committed) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
        }
        throw error;
    } finally {
        try {
            connection.setAutoCommit(true);
        } catch (SQLException ignored) {
            // With connection pools: mark connection unsafe
            // if state cannot be restored.
        }
    }
}
```

This is a **JDBC transaction illustration**, not a complete pattern for production copy-paste. With connection pools, follow pool policies to return connections in a clean state. Specifically:

- If `commit()` **actually succeeded** before the client cancelled, a later `rollback()` **cannot undo the completed commit**.
- If the **connection breaks during `commit()`** and the client receives no acknowledgment, the **commit outcome may be unknown** to the caller. Never blindly mark `FAILED` or retry the transaction.
- `statement.cancel()` is a cancellation request, not proof that rows were reverted.
- Driver `setQueryTimeout` is usually not an end-to-end deadline covering the entire HTTP request, full transaction, and post-query work.
- External side effects like PSP charges, emails, or queue publishes **do not automatically roll back** with a local JDBC transaction.

A solid design includes **operation IDs, transaction references, unique constraints, durable state, and reconciliation** for uncertain outcomes.

## 15. Cancelling HTTP Requests and Business Cancel APIs Must Be Separate Interfaces

For long-running jobs, separate:

- **Closing the request/stream:** caller no longer wants to keep receiving the response.
- **Sending a job cancellation request:** business logic asks the server to stop an accepted operation.

Illustrative API:

```http
POST /operations/op-874/cancel HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <token>
```

Server may return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /operations/op-874
Cache-Control: no-store

{
  "operationId": "op-874",
  "state": "CANCELLING"
}
```

`202` here means the **cancellation request was accepted for processing**; it does **not** mean the work has completely stopped.

The client then polls/checks:

```http
GET /operations/op-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-874",
  "state": "CANCELLED",
  "cancellationConfirmed": true
}
```

These routes, fields, and statuses are an **illustrative API contract**, not a mandatory HTTP standard. Depending on business rules, servers may return `200`, `202`, `204`, or `409` with clearly documented semantics.

### Cancellation Can Fail Because It Arrived Too Late

A cancel request may arrive after the operation already transitioned to `SUCCEEDED`:

```text
t=1000 ms  Operation commits successfully
t=1100 ms  Client sends POST /operations/op-874/cancel
t=1200 ms  Server replies: already completed, cannot cancel
```

Never record an operation as `CANCELLED` merely because the client sent a cancel command. Return the `SUCCEEDED` representation or a documented conflict response so the caller learns the real outcome.

### Cancellation Differs from Refunds/Reversals

In payments, **voiding an authorization**, **refunding**, **reversing**, and **cancelling an unstarted job** have distinct effects. A refund after a successful charge is **a new compensating operation**, not "turning back time" as though the original charge never happened.

**Never implement `GET /operations/{id}/cancel` as a state-mutating action**: GET carries safe semantics and can be prefetched/cached. Use a side-effecting method like POST per contract, check authentication/authorization, and prevent users from cancelling someone else's jobs.

## 16. State Machine for a Cancellable Operation

Instead of a single `cancelled` boolean, the system should model actual states:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING: worker starts
    ACCEPTED --> CANCELLED: cancelled before work
    RUNNING --> CANCELLING: cancel requested
    CANCELLING --> CANCELLED: safe stop confirmed
    CANCELLING --> SUCCEEDED: already committed
    RUNNING --> SUCCEEDED: completed
    RUNNING --> FAILED: definitive failure
    RUNNING --> UNKNOWN: external outcome uncertain
    CANCELLING --> UNKNOWN: external outcome uncertain
    UNKNOWN --> SUCCEEDED: reconcile confirms
    UNKNOWN --> FAILED: reconcile confirms no effect
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
```

**Understanding the states:**

| State | Meaning | What client should display |
|---|---|---|
| `ACCEPTED` | System accepted operation; may not be running yet | "Accepted" |
| `RUNNING` | Processing | "Processing" |
| `CANCELLING` | Cancel intent received, checking/stopping | "Cancelling" |
| `CANCELLED` | Cancellation confirmed per contract | "Cancelled" |
| `SUCCEEDED` | Business effect confirmed successful | "Completed" |
| `FAILED` | Definitive failure per business contract | "Failed" |
| `UNKNOWN` | External side effect unconfirmed | "Verifying" |

There is no requirement that every system use these exact state names. What matters is **not conflating `CANCELLING` with `CANCELLED`**, nor **`UNKNOWN` with `FAILED`**.

### Race Between Cancellation and Commit

```text
Worker A: checks cancelRequested == false
Client:  sends cancel request
Worker A: commits to DB
Cancel handler: sees commit already finished
```

If cancellation arrives past the **point of no return**, state must reflect the real outcome. To avoid logic races, the server needs **atomic state transitions**, transactions/locks, or compare-and-swap with matching conditions.

Pseudo-SQL example:

```sql
UPDATE operations
SET state = 'CANCELLED'
WHERE operation_id = ?
  AND state = 'ACCEPTED';
```

This statement can cancel an operation **not yet claimed by a worker** if the update succeeds and workers claim only when state is `ACCEPTED`. However, it is **insufficient** to cancel operations already `RUNNING` or holding external side effects. You need a full state machine and proper worker coordination, not just one `UPDATE`.

### Preventing Unauthorized Cross-Tenant Cancellations

Cancel/status APIs must verify operation ownership. An unguessable `operationId` **does not replace authorization**. Check tenant/user scope so clients cannot arbitrarily cancel backend jobs simply by knowing an ID.

## 17. Reverse Proxy/API Gateway: Client Disconnects, Upstream May Keep Running

A request path:

```text
Browser --HTTPS--> CDN --HTTPS--> Reverse Proxy --HTTP--> Orders
```

Each hop can maintain its own connection/stream. When the browser cancels:

1. CDN may receive a close/downstream reset signal.
2. CDN **may** cancel the hop to the reverse proxy, or may already have buffered request/response.
3. Reverse proxy **may** cancel the hop to Orders, or continue waiting on upstream per policy.
4. Orders may receive a cancel signal, or only discover it when writing the response.
5. DB/PSP may continue even after Orders knows the caller stopped waiting.

### NGINX Example: `proxy_ignore_client_abort`

NGINX provides `proxy_ignore_client_abort` in the HTTP proxy module. It controls how the upstream connection is handled when the client closes the connection without waiting for a response, per NGINX semantics.

Illustrative example, **not recommended to copy straight into production**:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8080;

    proxy_ignore_client_abort off;
    proxy_connect_timeout 1s;
    proxy_read_timeout 5s;
}
```

With `proxy_ignore_client_abort off` (typically the default in NGINX's HTTP proxy module), the proxy does not intentionally hold the upstream exchange open after the client stops waiting. With `on`, the proxy can continue the upstream exchange after the client closes. **Neither value guarantees that the Orders handler or DB automatically rolls back.**

Check your exact version, ingress controller, upstream connection reuse, buffering, streaming, and error logs. Platform-managed ingresses may restrict direct directive configuration.

### Other Timeouts Do Not Solve Cancellation on Their Own

- `proxy_read_timeout` usually measures the **interval between reads from upstream**, not an entire business deadline.
- `proxy_request_buffering` affects whether the proxy reads the full request body before forwarding upstream.
- `proxy_buffering` affects holding/forwarding response bodies.
- `send_timeout` governs sending responses downstream per NGINX semantics.
- `keepalive_timeout` normally manages idle connections between requests, not running handler duration.

If the proxy already forwarded `201`/`200` to the client before upstream fails, the proxy **cannot retroactively rewrite the status** to `502`/`504` in the same response; it may cut the stream.

## 18. Streaming, SSE, Uploads, and Backpressure When Caller Stops Waiting

Not every request is a small JSON payload.

### SSE/Event Streams

A `text/event-stream` endpoint can be designed to stay open for minutes or hours:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: heartbeat

event: update
data: {"id":42,"state":"RUNNING"}

```

If the browser closes `EventSource` or aborts the stream, the server should release **subscriptions, producers, and stream resources** per framework. However, if an event already triggered a data-writing task, closing the SSE stream **does not automatically cancel that task**.

Distinguish:

- **Connection liveness:** heartbeats keep the channel from appearing silent.
- **Application progress:** whether useful events arrive.
- **Operation cancellation:** asking a background task to stop per contract.
- **Stream cancellation:** stopping further event delivery to this subscriber.

### Aborted Request Body Uploads

When a user cancels an upload mid-way:

- The server may already have written a temporary file.
- The server may have received some chunks and must **delete/quarantine partial uploads** per policy.
- Applications must never "publish" a file whose body is incomplete per framing.
- `multipart/form-data` relies on boundaries; missing the final boundary means an incomplete upload.
- If the API supports resumable uploads, you need dedicated **upload session IDs, offsets, validators, and expiry**, never stitching raw bytes blindly.

### Aborted File Downloads

With `GET /files/42`, a client may close the stream after receiving 40% of the body. The backend may stop reading the file and free the stream. That **does not mean the file on the server was deleted**.

To resume later, use a Range/`206 Partial Content` contract, `ETag`/`If-Range`, and representation checks. A half-received client file must stay in **`.part`/incomplete** state, never marked complete merely due to `200 OK`.

### Backpressure and Stream Lifetime

A slow-reading client can trigger flow control that temporarily pauses the server from sending, especially in HTTP/2/3. A server noticing "cannot write new bytes" cannot assume the client cancelled; it may simply be backpressure. Release resources only on **explicitly defined signals and timeouts**, rather than guessing "no bytes moving = client cancelled."

## 19. Localhost Practice: Java Client Cancels, Server Counter Still Increments

This test demonstrates something concrete: **an HTTP client can cancel a call after the server performed a simple side effect**, and the side effect remains. This is not a database transaction or real payment demo.

Run strictly on **`127.0.0.1`** in a dev environment.

### Part A: Java Server Simulating Completed Work

Save as `CancellationServerDemo.java` (JDK 17+):

```java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public final class CancellationServerDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8099), 0
        );
        AtomicInteger created = new AtomicInteger();

        server.createContext("/work", exchange -> {
            try {
                if (!"POST".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }

                // DEMO side effect occurs before response is written.
                int value = created.incrementAndGet();
                System.out.println(
                    "Server applied side effect, count=" + value
                );

                // Simulate slow work after side effect.
                Thread.sleep(2500);

                byte[] body =
                    ("{\"created\":" + value + "}")
                    .getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                    "Content-Type", "application/json"
                );
                exchange.sendResponseHeaders(201, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }

            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                // Client may already have closed the connection.
                System.out.println(
                    "Response delivery failed: " +
                    e.getClass().getSimpleName()
                );
            } finally {
                exchange.close();
            }
        });

        server.createContext("/count", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                byte[] body = Integer.toString(created.get())
                    .getBytes(StandardCharsets.US_ASCII);

                exchange.getResponseHeaders().set(
                    "Content-Type",
                    "text/plain; charset=us-ascii"
                );
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println(
            "Demo on http://127.0.0.1:8099"
        );
        // Stop manually with Ctrl+C after testing.
    }
}
```

Run in terminal A:

```bash
java --add-modules jdk.httpserver CancellationServerDemo.java
```

The `created` counter stays **in RAM** and intentionally increments **before** the server sleeps 2.5 seconds and sends the response. This is purely an illustrative side effect; never use an in-RAM counter as production deduplication/transactions.

### Part B: Java Client Cancels After Server Received Request

Save as `CancellationClientDemo.java` (JDK 17+):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class CancellationClientDemo {
    private static final String BASE =
        "http://127.0.0.1:8099";

    private static int count(HttpClient client)
            throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/count"))
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req, HttpResponse.BodyHandlers.ofString()
        );
        if (res.statusCode() != 200) {
            throw new IllegalStateException(
                "GET /count status " + res.statusCode()
            );
        }
        return Integer.parseInt(res.body().trim());
    }

    public static void main(String[] args)
            throws Exception {

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        int before = count(client);

        HttpRequest create = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/work"))
            .timeout(Duration.ofSeconds(8))
            .POST(HttpRequest.BodyPublishers.noBody())
            .build();

        CompletableFuture<HttpResponse<String>> pending =
            client.sendAsync(
                create,
                HttpResponse.BodyHandlers.ofString()
            );

        // Wait for evidence server incremented counter,
        // rather than relying solely on Thread.sleep(100).
        int observed = before;
        for (int i = 0; i < 40; i++) {
            observed = count(client);
            if (observed > before) break;
            Thread.sleep(50);
        }

        if (observed <= before) {
            System.out.println(
                "Server action not observed; result uncertain"
            );
            pending.cancel(true);
            return;
        }

        System.out.println(
            "Server side effect already happened"
        );

        boolean cancelled = pending.cancel(true);
        System.out.println(
            "Caller future cancellation requested=" +
            cancelled
        );

        Thread.sleep(3000);
        System.out.println(
            "Count after caller cancellation=" +
            count(client)
        );
    }
}
```

Run in terminal B:

```bash
java CancellationClientDemo.java
```

**What to observe:**

1. Client calls `GET /count` first to record a baseline.
2. Client sends `POST /work` via `sendAsync()`.
3. Client polls `/count` until it sees the server **already incremented the counter**.
4. Client calls `pending.cancel(true)` while `/work`'s response is still delayed.
5. Client checks `/count` again. The counter **did not decrement** just because the client cancelled the HTTP exchange.
6. The server **may** log a write error when sending the response if the client closed the connection; that log does not undo the side effect.

Exact behavior of `cancel(true)` on connections/streams and server error logging varies across JDKs, OSes, and runs. If no side effect was observed before the polling loop timed out, the program prints **uncertain**, never assuming a commit.

### What Does This Demo Prove and Not Prove?

- **Proves:** stopping waiting / cancelling a client future is not a rollback mechanism for a side effect already executed by the server.
- **Does not prove:** every `POST` commits before cancellation, DB transactions can never be cancelled, or HTTP lacks stream resets.
- **Does not implement:** persistence, idempotency, authorization, production retries, hard real-time timeouts, or complex backpressure.

Maintain the mental model **caller wait state differs from business operation state** when building real APIs.

## 20. `curl`: Tool Timeout While Data May Already Have Been Written

With the localhost demo server running, you can test:

```bash
curl --silent --show-error \
  --max-time 0.3 \
  --request POST \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode} total=%{time_total}s\n' \
  'http://127.0.0.1:8099/work'
```

Then check:

```bash
curl --silent --show-error \
  'http://127.0.0.1:8099/count'
```

**Illustrative expectation:** curl can report exit code **28** due to a local transfer timeout before a response, yet the counter still increments **if the POST reached the server**. This cleanly illustrates "caller timed out, server already performed an operation."

### Exit Codes Are Not HTTP Statuses

| `curl` output | Interpretation |
|---|---|
| `exit=28 http=000` | Curl timed out before an applicable HTTP status; `000` is not an HTTP status |
| `exit=0 http=201` | Complete `201` response per curl; says nothing about side effects beyond contract |
| `exit=0 http=504` | Gateway returned HTTP `504`; does not prove upstream did no work |
| `exit=18 http=201` | Status `201` likely arrived, body truncated |
| `exit=56` | Likely failure receiving network data |
| `exit=22 http=503` | Fail-on-HTTP-status option like `--fail-with-body` active and `503` received |

If `curl` is killed or the client process exits, you still cannot assume the server never processed the request. This is the same issue: **caller stop signal differs from backend state**.

**Never use this demo pattern to trigger real payment transactions**. Send POSTs only to localhost or authorized sandbox APIs.

## 21. Retries and Idempotency After Cancellation

A caller may cancel because the user clicked Cancel or a deadline expired, and later the user clicks **Retry**. Separate:

- **Retrying an attempt** within the **same operation**;
- **Creating a new operation** with an independent business intent;
- **Requesting cancellation of the old operation** before creating another.

Per RFC 9110, `GET` and `HEAD` are safe and idempotent; `PUT` and `DELETE` have idempotent semantics; `POST` is not guaranteed idempotent. Actual behavior also depends on contract and implementation.

### For Order/Payment POSTs

A common contract mechanism is a stable `Idempotency-Key`:

```http
POST /payments HTTP/1.1
Host: api.example.test
Idempotency-Key: op-874
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999}
```

After the client stops waiting, if replaying the same **payment intent**, **do not generate a new key**. Replay the **same key** only when the server **actually supports idempotency**, scope/retention are valid, payload is unchanged, quota/deadline remain, and reconciliation applies.

The header itself **does not** force deduplication on the server. The backend needs atomic claim/unique constraints, payload fingerprinting, `PENDING/UNKNOWN/SUCCEEDED/FAILED` states, and crash recovery between external side effects and result storage.

### Is Cancelling First and Immediately Retrying Enough?

No. For side-effecting business operations:

```text
Client: aborts waiting on POST A
Client: sends POST B with a new key
Server: A is still running or already committed
Server: B is also accepted
```

Even though the UI saw neither call "still running," the server may execute **two operations**. If the user wants to discard the old operation, you need a **business cancel API + state confirmation**, or domain logic that handles conflicting operations on the same resource.

### Shared Deadline

```text
Total interaction budget: 3000 ms
Attempt 1: 1500 ms then aborted due to timeout
Status query: 300 ms
Backoff: 200 ms
Remaining: 1000 ms before margin
```

Do not grant a fresh 3 seconds to an attempt if the goal is finishing the same user interaction inside the overall deadline. For operations needing minutes of reconciliation, switch to a **separate async workflow** with clear TTL/cadence rather than holding a synchronous HTTP request open indefinitely.

## 22. Logging, Tracing, and Knowing "Which Side Cancelled"

A multi-hop system should record a **shared timeline** carrying operation ID and request/trace ID:

```text
client:
  operation_id=op-874
  attempt=1
  method=POST
  route=/orders
  cancel_initiator=user
  caller_result=aborted
  http_status=none
  elapsed_ms=420

gateway:
  trace_id=tr-874
  client_disconnected=true
  upstream_cancel_requested=true
  upstream_response_complete=false

orders:
  operation_id=op-874
  request_received=true
  business_state=SUCCEEDED
  db_commit_confirmed=true
  response_delivery_to_client=unknown
```

This is an **illustrative log schema**, not standard headers. Looking only at `client_result=aborted`, you cannot conclude `business_state=CANCELLED`.

### Fields to Distinguish

| Field | Used to know |
|---|---|
| `cancel_initiator` | User, deadline, caller shutdown, proxy, server |
| `cancel_requested_at` | When cancellation intent appeared? |
| `cancel_observed_at` | When the hop/server observed the signal? |
| `cancel_effective_at` | Did business work actually stop, and when? |
| `operation_id` / idempotency ref | One intent across multiple attempts |
| `trace_id` / `request_id` | Links client–gateway–server |
| `request_body_complete` | Did server receive full request? |
| `response_headers_sent` / `http_status` | Was status sent/received? |
| `response_body_complete` | Did response finish transferring or truncate? |
| `db_commit_confirmed` | Is there commit proof or is it still `UNKNOWN`? |
| `business_state` | `RUNNING`/`CANCELLING`/`CANCELLED`/`SUCCEEDED`/`FAILED`/`UNKNOWN` |
| `upstream_cancel_requested` | Did proxy attempt cancelling upstream? |
| `resource_release_ms` | How long to free threads/DB/streams after cancel? |

**A "response sent" log does not prove the client read the full body.** Likewise, a client "cancelled" log does not prove the backend rolled back. Use **waterfall tracing**, aligning events by timestamp with clock skew considered, without summing nested span durations.

### Never Log Secrets

Avoid logging raw `Authorization`, cookies, card data, full queries containing tokens, payment payloads, or keys that act as secrets. Logging route templates, protected operation references, exception types, and business states suffices for diagnosis.

## 23. Multi-Layer Cancellation Test Matrix

Run tests in **localhost/staging or authorized environments**; never deliberately drop connections, blast slow requests, or disrupt real transactions.

| Scenario | When cancelled | What to verify |
|---|---|---|
| **A. Before DNS/connect** | Very early caller abort | No fabricated HTTP status |
| **B. During TCP/TLS handshake** | Local timeout/cancel | Do not assign `408`/`504` without a response |
| **C. During body upload** | Client closes mid-request | Did backend receive full or partial? Cleanup temp files? |
| **D. After server receives body** | Cancel before processing | Does server implement cooperative cancellation? |
| **E. During read-only DB query** | Client leaves | Do JDBC cancel/timeouts free the query? |
| **F. After DB commit** | Client aborts before response | Business state stays `SUCCEEDED` |
| **G. During external PSP call** | Server receives cancel | State becomes `UNKNOWN` + reconciliation instead of fake rollback |
| **H. Response headers arrived** | Abort mid-body | Status known, body incomplete |
| **I. HTTP/2 stream reset** | Cancel one stream | Sibling streams on connection can continue |
| **J. HTTP/3 stream cancel** | QUIC stream stopped | Does not synthesize HTTP `504` |
| **K. Gateway buffering** | Client closes after upload | Upstream may still receive buffered request |
| **L. Gateway cancel propagation** | Client disconnects | Check whether upstream task/DB actually stops |
| **M. SSE subscriber cancels** | EventSource/stream closed | Subscription freed, background job does not auto-cancel |
| **N. Client timeout then retry POST** | Retry keeps or rotates key? | No duplicate operation created |
| **O. Cancel API races commit** | Cancel arrives near commit | Accurate terminal state, never falsely reports `CANCELLED` |
| **P. Server restarts after cancel** | Operation `PENDING`/`UNKNOWN` | Recovery and reconciliation work |
| **Q. Unauthorized cancel** | User A cancels User B's job | Authorization blocks it |
| **R. Multi-hop deadline** | Caller exhausted budget | Downstream avoids wasted work past policy |

### How to Draw Conclusions from Tests

Do not only check `future.isCancelled()` or verify the UI spinner vanished. For each case, cross-check:

1. When did the caller **stop waiting**?
2. Did any real HTTP response status arrive?
3. Did the gateway **send/receive upstream cancellation**?
4. Did the backend observe the signal and **stop partial work**?
5. Did the DB/PSP **commit or emit side effects**?
6. Were workers/connections/streams/locks **released**?
7. Can the client **look up final state** via a stable ID?

## 24. Common Mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| `AbortController.abort()` = "server cancelled order" | Only cancels caller/HTTP exchange | Business cancel API + status tracking |
| Java `future.cancel(true)` interrupts server | Remote server does not run on client thread | Cooperative cancellation + transport signaling |
| `orTimeout()` stops background tasks | Future timeout does not guarantee halting side effects | Tokens/deadlines/driver cancellation |
| HTTP/2 `RST_STREAM` = HTTP 504 | Stream reset differs from response status | Log exact protocol signal |
| NGINX `proxy_ignore_client_abort off` rolls back DB | Proxy only controls upstream exchange | Separate server/DB cancellation policies |
| Client closed, so no need to check commit | Side effects may already have happened | Idempotency/reconciliation |
| `Broken pipe` caused business failure | May be consequence of client cancelling first | Compare timelines/causes |
| Recording `CANCELLED` immediately on Cancel click | Commit may already have finished | `CANCELLING` then confirm state |
| `202` from cancel endpoint means stopped | `202` only confirms acceptance for processing | GET status until terminal state |
| Post-commit cancel treated as rollback | Commit is durable | Compensation/refund if contract supports |
| Every POST retry generates a new key | Can create two operations | Stable operation/idempotency key |
| Cancelling SSE request cancels background job | Stream is a subscription, not the job | Cancel job separately per contract |
| Not closing body stream when abandoning reads | Leaks connections/resources | Close/cancel stream per library |
| Cancelling DB query without transaction cleanup | Locks/connections can stay held | Roll back when valid, free resources |
| Client deadline 3s while DB runs 30s | Wastes resources and risks cascading failures | Remaining budget + local caps |
| Trusting only client error logs | Misses server-side commits | Traces + operation status |
| Allowing users to cancel another tenant's job | Serious authorization flaw | Authenticate + authorize cancel/status |

## 25. Self-Check Exercises

**Question 1.** User clicks Cancel and JavaScript calls `controller.abort()`. Is it certain the server did not create the order?

**Answer:** No. Caller-side abort signals do not confirm the backend never received or committed.

**Question 2.** Java `CompletableFuture.orTimeout(3, SECONDS)` throws timeout. Is the `supplyAsync` task guaranteed to have stopped?

**Answer:** No. The future can complete exceptionally while the background task keeps running.

**Question 3.** Client received `201 Created` before the JSON body truncated after cancellation. Should it re-POST the order with a new key?

**Answer:** Not automatically. Query by operation/resource ID or idempotency contract to avoid duplicates.

**Question 4.** Server receives full `POST` body, starts DB query, caller closes TCP connection. Does the server always get `InterruptedException` immediately?

**Answer:** No. The handler may only find out on network read/write or if the framework propagates cancellation; the JDBC query may keep running.

**Question 5.** HTTP/2 cancels a stream with `RST_STREAM`. Must it close other streams on the same connection?

**Answer:** No. One stream can cancel independently of remaining streams.

**Question 6.** Is QUIC `STOP_SENDING` equivalent to `504 Gateway Timeout`?

**Answer:** No. It is a QUIC stream signal, not an HTTP status.

**Question 7.** Why doesn't `Statement.cancel()` guarantee the transaction rolled back?

**Answer:** It requests statement cancellation per driver/DB; transactions have separate lifecycles/commits, and cancellation outcomes can be uncertain.

**Question 8.** Payment committed at t=1.0s. Cancel request arrives at t=1.2s. Should the server report the payment as `CANCELLED`?

**Answer:** Not if cancellation cannot undo the commit. Report the true state `SUCCEEDED` or use a separate refund/compensation workflow.

**Question 9.** `POST /operations/op-1/cancel` returns `202 Accepted`. Can the UI immediately show "Fully cancelled"?

**Answer:** No. `202` only means the request was accepted for processing; poll operation status or confirm per contract.

**Question 10.** Does `GET /operations/op-1/cancel` align with safe GET semantics if it actually stops the job?

**Answer:** No. GET should not cause client-intended state mutations. Use a side-effecting method like POST per contract.

**Question 11.** Client cancels an SSE subscription. Must the background event-producing job be cancelled?

**Answer:** No. Closing a stream/subscriber differs from cancelling the background business job.

**Question 12.** Proxy buffered the entire POST body, then the browser disconnected. Can the backend still receive the request?

**Answer:** Yes. The proxy may have forwarded it or continue upstream depending on config and timing.

**Question 13.** NGINX has `proxy_ignore_client_abort`. Does `off` automatically roll back the upstream database?

**Answer:** No. That directive only affects the upstream exchange/connection per NGINX; server/DB must manage cancellation themselves.

**Question 14.** Java HttpClient `sendAsync` finishes the response just before the caller invokes `cancel(true)`. Is cancel guaranteed to succeed?

**Answer:** No. Completion and cancellation race; `cancel` may return `false` if the future already completed.

**Question 15.** Why shouldn't you generate a new UUID for each retry of a single payment?

**Answer:** A stable operation ID/idempotency key lets the server recognize attempts of the same intent and block duplicate side effects per contract.

**Question 16.** Client times out after backend received the request yet before any response. Should client logs record `http_status=504`?

**Answer:** Only if an actual 504 response came from a gateway/proxy. Local timeouts do not generate HTTP statuses.

**Question 17.** A download is cancelled at 40%. May `.part` be renamed to the final filename?

**Answer:** No. Keep incomplete state, and optionally resume via Range/validator if supported by contract.

**Question 18.** Server receives cancel after calling a PSP without confirmation yet. Should it mark `FAILED` immediately?

**Answer:** No. Outcome may be `UNKNOWN`; query provider/reference, idempotency, and reconcile before finalizing.

**Question 19.** Why can't you measure only client latency while ignoring DB/worker state logs?

**Answer:** Caller wait termination can occur much earlier than commits. Without server evidence, you cannot tell whether the operation stopped or continued.

**Question 20.** What is the difference between `CANCELLING` and `CANCELLED`?

**Answer:** `CANCELLING` means cancel intent was received with no confirmed stop yet. `CANCELLED` means cancellation was confirmed per contract.

## Key Takeaways

- **Stop waiting, cancel HTTP stream, and cancel business work are three distinct levels.** Client aborts or future cancellations do not prove the server stopped.
- A server may **receive the full request, commit, and only notice the client left** while writing the response; `Broken pipe` can be a consequence, not the root cause.
- HTTP/1.1 connection close, HTTP/2 `RST_STREAM`, and QUIC `RESET_STREAM`/`STOP_SENDING` are transport/stream signals, **not rollback commands** or status `504`.
- Java `CompletableFuture.orTimeout` only alters waiting per API; real cancellation requires **cooperative checkpoints, driver cancellation, deadlines, and cleanup**.
- Side-effecting operations require **stable operation IDs, idempotency, transaction boundaries, state machines, and reconciliation**. Keep `UNKNOWN` and `CANCELLING` until final proof exists.
- **Business cancel APIs** (e.g., `POST /operations/{id}/cancel`) are separate contracts; HTTP `202` on cancel **does not mean cancellation finished**.
- Combine **client–proxy–server–DB tracing**, logging who initiated cancel, who observed it, whether side effects committed, and when resources were freed.
- For streaming/uploads/downloads, cancellation must clean up **partial resources/subscriptions** without treating incomplete data as valid results.

### References

- [RFC 9110 — HTTP Semantics: safe/idempotent methods, 202, 408, 504](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing and connection lifecycle](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: RST_STREAM, GOAWAY, multiplexing](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport: RESET_STREAM, STOP_SENDING](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — AbortSignal.any()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/any_static)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — Statement.cancel()](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#cancel())
- [NGINX — proxy_ignore_client_abort](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_client_abort)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
