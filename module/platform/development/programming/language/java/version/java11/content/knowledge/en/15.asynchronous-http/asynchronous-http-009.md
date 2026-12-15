# Cancellation, Interruption, and Transport Responsiveness in Asynchronous HTTP (Java 11)

## 1. Lesson Objectives

With `java.net.http.HttpClient`, a Java 11 application can send an HTTP request via `sendAsync(...)` and immediately receive a `CompletableFuture<HttpResponse<T>>`. However, **a user cancelling an operation**, **a future transitioning to the cancelled state**, **a waiting thread being interrupted**, **the transport stopping sending/receiving**, and **the server actually stopping processing** are **not equivalent** events.

Example: a user closes the screen while an order-creation request is being sent. The application may stop waiting for the response in a split second, yet the request already reached the server and the order was still created. If retried unconditionally afterward, the business action could execute twice.

This lesson helps you:

- Distinguish cancelling a `CompletableFuture` from stopping an HTTP exchange and server-side effects.
- Understand what Java 11 supports and **does not guarantee** when `cancel(...)` is called.
- Distinguish `Thread.interrupt()`, `InterruptedException`, `CompletableFuture.get()/join()`, and `HttpClient.send()`.
- Choose `HttpRequest.timeout(...)`, `connectTimeout(...)`, `orTimeout(...)`, business deadlines, and cancellation for the right purposes.
- Understand HTTP/1.1 and HTTP/2 transport behavior on newer JDKs without retroactively assuming those guarantees for Java 11.
- Design an HTTP client that remains responsive under load, streaming bodies, cancellation, concurrency limits, and shutdown.
- Practice with **standalone runnable Java 11** code alongside real HTTP integration snippets whose limitations are clearly stated.

The APIs presented remain useful on modern JDKs; JDK-version differences are explicitly separated. Never treat implementation details or a single test run as protocol guarantees.

## 2. Four State Layers That Must Be Kept Separate

| Layer | Action/event | What you actually know | What **must not be inferred** |
| --- | --- | --- | --- |
| **Application Future** | `future.cancel(true)` | The future may transition to completed exceptionally with `CancellationException` | Network stopped; server never received the request |
| **Waiting thread** | `thread.interrupt()`, `InterruptedException` | Thread received an interrupt signal; wait call may terminate with an exception | HTTP exchange was definitely cancelled |
| **HTTP transport** | Attempt to cancel exchange, close connection, reset HTTP/2 stream | Client may try to free resources depending on implementation/JDK | Zero bytes left the client; resources freed instantaneously |
| **Server business logic** | Receiving and processing POST/PUT/GET | Depends on actual server state | Client-side cancel rolled back a committed transaction |

A cancelled future determines only **how the caller receives future results**. Transport and server may be in different states. That is why idempotency, task-status lookups, and controlled shutdown designs are required for operations with side effects.

### Timeline Diagram of a Real-World Scenario

```text
T0 client calls sendAsync(POST create order)
T1 request bytes travel across the network
T2 server begins executing business logic
T3 user clicks "Cancel"
T4 client calls future.cancel(true)
T5 future delivers CancellationException to waiter
T6 server may still commit business transaction
T7 connection release may occur later
```

This is **one possible scenario**, not a mandatory order for every request. Never use `isCancelled()` to conclude the server abandoned the transaction.

## 3. How Java 11 Differs from Modern JDKs in Cancellation Guarantees

### 3.1. What Does the `CompletableFuture` Contract Say?

In Java 11, `CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the future **by cancellation**, a form of exceptional completion. Waiters on the future may receive `CancellationException` (or an exception wrapping it in dependent stages).

For a plain `CompletableFuture`, the `mayInterruptIfRunning` parameter **does not directly control the executing thread** because `CompletableFuture` does not directly own the background operation. Calling `cancel(true)` vs `cancel(false)` **does not constitute** two guaranteed interrupt/non-interrupt mechanisms for I/O unless a specific implementation supplies extra behavior.

Consequences:

- `future.isCancelled()` describes the future's state, **not** proof that the network stopped.
- `future.isDone()` can be `true` due to success, failure, timeout, or cancellation; it does **not** mean success.
- Dependent stages like `thenApply(...)` may fail following upstream, but cancelling one stage **does not automatically guarantee** cancelling exchanges in another stage.
- Once a task has completed, `cancel(...)` does not turn a response into cancelled.

### 3.2. Java SE 11 `java.net.http` Javadoc

The **Java 11** `java.net.http` package documentation states that calling `cancel` on a `CompletableFuture` returned by the HTTP API **may not interrupt the underlying operation**, although it remains useful for causing incomplete dependent stages to terminate exceptionally.

Therefore, if **your code and runtime target JDK 11**, treat `sendAsync(...).cancel(true)` as **cancelling the application's interest in receiving the result**, **not a guarantee that transport will halt**. Some releases may include implementation patches, but never build business contracts around behavior not guaranteed by the Java SE 11 specification.

### 3.3. JDK 16+/17/21/25: Stronger Cancellation Effort, Still Best Effort

Javadocs on newer JDKs specify that the **default `HttpClient` implementation** returns cancellable futures capable of cancelling the HTTP exchange. On a cancellable, incomplete future, `cancel(true)` **attempts** to cancel the exchange to release resources sooner:

- Cancellation **is not guaranteed to take effect at an exact instant**.
- The request **may still already have been sent**, because work can execute asynchronously on another thread.
- Underlying resources may only be released **asynchronously**.
- With **HTTP/1.1**, cancellation attempts may cause the underlying connection to be **abruptly closed**.
- With **HTTP/2**, cancellation attempts may **reset the stream**; certain cases (especially interruption of `send()`) may affect the entire connection.

**Do not interpret "cancellable" as "server definitely did not process it".** Transport details are **best effort of the default JDK HttpClient**, not a remote cancellation transaction with global guarantees. For other clients or implementations, consult their specific documentation.

### 3.4. Decision Table by JDK

| Scenario | Java 11 | Modern JDK documenting cancellable HTTP futures |
| --- | --- | --- |
| Calling `cancel(true)` on incomplete future | Future can become cancelled; no guarantee of interrupting I/O | Future becomes cancelled; **attempts** to cancel HTTP exchange on default implementation |
| `isCancelled() == true` | Proves only that the future was cancelled | Still **does not** prove the server has not processed it |
| Catching `InterruptedException` in `send()` | Waiting thread interrupted; Java 11 makes no specific promise to cancel transport in `send` docs | Default JDK client attempts to cancel exchange per newer Javadocs, without instant guarantee |
| `sendAsync` already returned `HttpResponse<InputStream>` | Future may have completed even though body stream is unread | Same; body stream must be managed directly |
| Only want to limit wait time for result | Use timeouts/deadlines | Use timeouts/deadlines plus JDK-appropriate cancellation/cleanup |

This table prevents **projecting newer JDK behavior onto Java 11**, while keeping knowledge applicable to systems upgrading today.

## 4. `Thread.interrupt()` Differs from `CompletableFuture.cancel()`

### 4.1. Interrupt Is a Signal to a Thread, Not to the HTTP Server

`Thread.interrupt()` sets a thread's interrupt status. Many blocking operations supporting interruption (such as `Thread.sleep`, `Object.wait`, `Future.get`) will throw `InterruptedException`. However, a thread stops work cleanly only if code is currently waiting or actively checks and cooperates with that signal.

Normally, when a waiting method throws `InterruptedException`, **the interrupt flag is cleared**. If you cannot propagate the exception to the caller, restore it:

```java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Record stop request or propagate to coordinating layer.
}
```

This is an **excerpt**. Never catch `InterruptedException`, ignore it, and continue doing long work as if nothing happened. When upper layers also rely on interruption to shut down, swallowing interrupts can cause slow shutdowns or hangs.

### 4.2. Synchronous `send()` vs Asynchronous `sendAsync()`

```java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

`send()` is a **synchronous** call declaring `throws IOException, InterruptedException`. If the waiting thread is interrupted, the caller can receive `InterruptedException`. With newer default JDK clients, docs note an attempt to cancel the exchange, though the request may already have reached the server; on Java 11, do not assume that guarantee.

Conversely:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
```

`sendAsync()` returns with a future without making the caller wait. Interrupting **the thread that called `sendAsync` after it has already returned** is not a reliable way to cancel an exchange being driven by other threads. To express cancellation intent, manage the future/cancellation token and HTTP resources per target JDK.

### 4.3. `get()` and `join()` Have Different Waiting Behaviors

| Wait method | When future is cancelled | When **waiting thread** is interrupted |
| --- | --- | --- |
| `future.get()` | May throw `CancellationException` | Throws `InterruptedException` while waiting; caller must handle |
| `future.get(timeout, unit)` | May throw `CancellationException` | May throw `InterruptedException`; if wait expires, throws `TimeoutException` |
| `future.join()` | Throws `CancellationException` for cancelled future | **Does not** declare `InterruptedException`; does not treat thread interrupt as cancelling the future |
| `future.orTimeout(...)` | If future already cancelled, timeout does not make it succeed | Sets mechanism to complete future upon expiration; **does not** prove transport stopped |

**Very important:** `get(timeout, unit)` limits only **the wait time of the `get` call**. When it throws `TimeoutException`, the underlying future **is not automatically cancelled**. You need a follow-up policy: keep waiting, cancel the future, halt business work, or notify the caller.

## 5. `orTimeout`, `completeOnTimeout`, and HTTP Request Timeout

Java 11 offers several deadline mechanisms that do not replace one another:

| API | Primary effect | When useful |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(Duration)` | Time limit for establishing a new connection (per HTTP client contract) | Avoid hanging too long during connect |
| `HttpRequest.Builder.timeout(Duration)` | HTTP request time limit per `HttpRequest` Javadoc; may throw `HttpTimeoutException` | Bound request duration per application policy |
| `future.get(n, TimeUnit.SECONDS)` | Limits how long the **caller waits for the result**, without failing the future | Caller has its own wait deadline |
| `future.orTimeout(n, unit)` | **That same future** completes exceptionally with `TimeoutException` if unfinished by deadline | Expressing timeouts inside a `CompletableFuture` chain |
| `future.completeOnTimeout(value, n, unit)` | **That same future** completes normally with a fallback value on expiration | Only valid if fallback cannot mislead users into assuming the original operation succeeded |
| `future.cancel(true)` | Attempts to cancel the future; transport impact varies by JDK | User aborts task, workflow no longer needs result |

**`orTimeout` is not a dedicated HTTP transport cancellation call.** On Java 11, completing a future due to timeout also **does not guarantee** underlying HTTP I/O has stopped. Therefore, never rely solely on `orTimeout` to control active sockets or in-flight requests.

Illustrative **excerpt** for an application-created future:

```java
CompletableFuture<String> result = new CompletableFuture<>();
result.orTimeout(3, TimeUnit.SECONDS);

// If still incomplete after 3 seconds, result completes with TimeoutException.
// This does not automatically cancel any network request.
```

Requires importing `java.util.concurrent.CompletableFuture` and `java.util.concurrent.TimeUnit`. `orTimeout` **returns the same future**, not a separate "timeout wrapper" future. If called on a `sendAsync` future, it can mutate the state of that exact future and dependent stages.

**Do not use `completeOnTimeout("OK", ...)` to pretend the server succeeded:** if the real task is still running, a fake success result can corrupt business state.

## 6. Standalone Runnable Java 11 Code: Verifying Cancellation and Interruption Without Network Dependencies

The following program illustrates **`CompletableFuture` states** and **waiting-thread interruption** using standard Java 11 operations. It **makes no HTTP calls** and **does not simulate transport interruption**; that boundary must be kept in mind when reading the output.

Create the file **`FutureCancellation11Demo.java`**:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;

public class FutureCancellation11Demo {
    public static void main(String[] args) {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<Integer> dependent =
                source.thenApply(String::length);

        boolean cancelled = source.cancel(true);

        System.out.println("cancel returned: " + cancelled);
        System.out.println("source cancelled: " + source.isCancelled());
        System.out.println("source done: " + source.isDone());
        System.out.println("dependent exceptional: "
                + dependent.isCompletedExceptionally());

        try {
            source.join();
        } catch (CancellationException ex) {
            System.out.println("source join: CancellationException");
        }

        try {
            dependent.join();
        } catch (CompletionException ex) {
            System.out.println("dependent cause: "
                    + ex.getCause().getClass().getSimpleName());
        }

        CompletableFuture<String> timed = new CompletableFuture<>();
        CompletableFuture<String> returned =
                timed.orTimeout(5, TimeUnit.SECONDS);

        System.out.println("orTimeout same future: " + (timed == returned));
        timed.complete("ready");
        System.out.println("completed value: " + timed.join());

        // Illustrates interrupt only on an interruptible waiting operation.
        Thread.currentThread().interrupt();
        try {
            Thread.sleep(1);
        } catch (InterruptedException ex) {
            System.out.println("sleep interrupted: yes");
            Thread.currentThread().interrupt();
        }
        System.out.println("interrupt restored: "
                + Thread.currentThread().isInterrupted());
        Thread.interrupted(); // Clear demo flag before exiting.
    }
}
```

Compile/run with **JDK 11** (or newer JDK with `--release 11`):

```bash
javac --release 11 -encoding UTF-8 FutureCancellation11Demo.java
java FutureCancellation11Demo
```

Expected **deterministic, network-independent** output:

```text
cancel returned: true
source cancelled: true
source done: true
dependent exceptional: true
source join: CancellationException
dependent cause: CancellationException
orTimeout same future: true
completed value: ready
sleep interrupted: yes
interrupt restored: true
```

Explanation:

1. `source` was incomplete when `cancel(true)` was called, so cancellation succeeded and `isCancelled()/isDone()` both became `true`.
2. `dependent` requires `source`'s normal result, so it also completes exceptionally; its `join()` throws `CompletionException` wrapping `CancellationException`.
3. `source.join()` throws `CancellationException` directly.
4. `orTimeout` returns the **exact same** `timed` object. Code completes `timed` immediately with `"ready"` before the 5-second deadline, so no timeout occurs.
5. After setting the interrupt flag, `Thread.sleep` immediately throws `InterruptedException`; the `catch` restores the flag, so the next line prints `true`. The final `Thread.interrupted()` merely cleans up the demo state.
6. **No transport conclusions** follow from this example because the program performs no HTTP exchange. Evaluating real network cancellation requires testing against a server recording when requests arrive and when clients disconnect.

## 7. Java 11 Snippet Integrating `sendAsync` with Cancel and Deadlines

The following is an **excerpt inside a method**, requiring an already created `HttpClient` `client`, a valid endpoint `uri`, and application-level client lifecycle management:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> exchange =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Integer> status =
        exchange.thenApply(HttpResponse::statusCode);

// User or workflow no longer needs the request:
boolean accepted = exchange.cancel(true);

// accepted/isCancelled only report future state.
// Java 11 does NOT guarantee transport stopped and
// does not prove the server never processed the request.
```

Requires importing `java.net.http.HttpRequest`, `java.net.http.HttpResponse`, `java.net.http.HttpClient`, `java.time.Duration`, and `java.util.concurrent.CompletableFuture`; `status` is a dependent future (which may terminate exceptionally upon cancellation). Do not treat this excerpt as a standalone runnable network program since it requires a live server.

**Why keep `exchange` separately?** If you only store `status` and call `status.cancel(true)`, you are acting on a **dependent future**, with no guarantee of cancelling the upstream exchange. When requesting cancellation of the overall request, keep a reference to the future returned directly by `sendAsync`. Even so, Java 11 still makes no promise to halt I/O.

### 7.1. Do Not Apply `cancel` Mechanically to GET/POST

Cancel is meaningful only at the resource/caller layer; business requirements must also evaluate HTTP methods and idempotency:

- **GET** is normally designed to cause no business side effects, though the server may still have processed it, written audit logs, consumed resources, or triggered unintended behavior on poorly designed endpoints.
- **POST** creating orders/payments may already have committed even if the future was cancelled; retries require an **idempotency key** and server-side deduplication support.
- **PUT/DELETE** carry idempotent semantics under HTTP when properly implemented, yet that still does not mean the server can be reliably cancelled; understand the exact endpoint contract, update preconditions, and correctness guarantees.
- A request may already have transmitted part of its request body; cancellation does not guarantee the body never reached the server.

Transport optimizations **do not replace** retry policies, deduplication, and business state lookups on the target system.

## 8. `send()` and Handling `InterruptedException` Properly

When synchronous `send()` is needed, never let interrupts be swallowed:

```java
static HttpResponse<String> fetch(
        HttpClient client, HttpRequest request)
        throws IOException, InterruptedException {
    try {
        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw ex;
    }
}
```

This is an **illustrative method** requiring imports for `java.io.IOException`, `java.net.http.HttpClient`, `HttpRequest`, and `HttpResponse`. This both restores the interrupt status and escalates the stop decision to the caller. The caller can stop the workflow or record cancellation.

Note:

- `InterruptedException` proves **the API-calling thread was interrupted**, not that the server has not processed the request.
- For Java 11, `send`'s Javadoc only declares interruption; do not assume transport cancellation guarantees from newer JDKs.
- For modern JDKs, the default client **attempts** to cancel the exchange when `send()` is interrupted, without guaranteeing exact timing or absolute effect.
- Never immediately retry a POST after `InterruptedException` without knowing the server-side transaction state.

### What If Only a Thread Calling `get()` on a Future Is Interrupted?

```java
try {
    HttpResponse<String> response =
            exchange.get(2, TimeUnit.SECONDS);
    process(response);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Decide policy for the separately running exchange.
} catch (TimeoutException ex) {
    // Only get wait timed out: exchange is not necessarily cancelled.
}
```

This is an **excerpt** requiring additional handling for `ExecutionException` and related exceptions, plus imports for `TimeUnit` and `TimeoutException`. `process(response)` is an application-defined business method. Do not attempt to compile this excerpt standalone.

If you need to request cancelling the exchange after a `get` timeout/interrupt, code can call `exchange.cancel(true)`, though **transport impact depends on the JDK**. Interrupting a thread waiting on a future does not automatically mean the HTTP client must stop background thread work.

## 9. Streaming Response Bodies: Future Completion Does Not Mean Body Processing Is Done

`HttpClient.sendAsync` can use various `BodyHandler<T>` implementations:

| Body handler | `T` | Cancellation-related meaning |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `String` | Body accumulated into a string; consider memory for large responses |
| `BodyHandlers.ofByteArray()` | `byte[]` | Body accumulated into a byte array; bound sizes |
| `BodyHandlers.ofInputStream()` | `InputStream` | Future may complete once the stream is provided, **before the caller reads the whole body** |
| `BodyHandlers.ofLines()` | `Stream<String>` | Caller must consume/close the stream, and future may complete before all lines are read |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Caller subscribes, issues `request(n)`/`cancel()`, and manages Flow backpressure |

**Common trap:** a `CompletableFuture<HttpResponse<InputStream>>` already has `isDone() == true` once `HttpResponse` and the stream are supplied. Calling `future.cancel(true)` then usually returns `false` because the future is already complete. This does **not** mean the body finished downloading or no I/O remains. To stop reading the body, **close the `InputStream`**:

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = body.read(buffer)) != -1) {
        if (shouldStop()) {
            break;
        }
        consume(buffer, count);
    }
}
```

This is an **excerpt** requiring imports for `InputStream`, `IOException`, and `HttpResponse`; `shouldStop()` and `consume(...)` are undefined business functions, not a standalone runnable program. When the loop breaks early, `try-with-resources` closes the stream. Depending on protocol and exchange state, early closing can affect connection reuse. Do not leave body streams open expecting future cancellation to handle them.

With a custom response-body `Flow.Subscriber`, if unable to continue, call `Flow.Subscription.cancel()` and release application-owned resources. `cancel()` is **best effort**: the publisher may still emit in-flight signals and is not required to emit `onComplete` or `onError` after cancellation. When safe to finish reading data, continue supplying demand until terminal completion to release resources cleanly.

## 10. Responsiveness of HTTP Transport and Application

"Having cancellation" does not equal "a responsive application". An asynchronous HTTP service can still stall due to queues, backpressure, slow callbacks, huge bodies, or missing timeouts.

### 10.1. Do Not Block Response-Processing Threads

`sendAsync` typically returns a future right away, yet downstream callbacks may execute on the thread completing the future or the default executor depending on `CompletionStage` usage:

```java
exchange.thenApply(HttpResponse::body)
        .thenApply(this::parseLargeDocument);
```

This is an **excerpt inside a class having `parseLargeDocument`**, not standalone runnable code. If heavy parsing blocks for long, it can delay other callbacks, increase latency, and pressure CPU. For CPU-intensive work, choose `thenApplyAsync` with an `Executor` sized for system capacity.

```java
CompletableFuture<Result> parsed =
        exchange.thenApply(HttpResponse::body)
                .thenApplyAsync(this::parseLargeDocument, cpuExecutor);
```

This is an **excerpt requiring definitions for `Result`, `parseLargeDocument`, and `cpuExecutor`**. Bound concurrency/queues per real load rather than spawning threads unboundedly. Using a dedicated executor also does not automatically clean up HTTP I/O resources still running after a future is cancelled.

### 10.2. Place Deadlines at the Right Layers

Designs typically include:

1. **Connect timeout**: limit for establishing a new connection.
2. **Request timeout**: limit for executing the HTTP request per API.
3. **Business deadline**: caller does not wait past acceptable limits.
4. **Cancellation policy**: stop consuming results, cancel transport if supported by implementation, or close supplied body streams.
5. **Shutdown deadline**: when the application shuts down, wait a bounded interval before applying remaining stop policies.

Never slap the same number onto every layer without analyzing actual behavior. If an operation has a long-running streaming body, check how timeouts interact with response bodies on your exact JDK; do not assume `orTimeout(5s)` always halts all byte I/O after 5 seconds.

### 10.3. Separate Cancelling Results from Releasing Resources

When a user navigates away from a page, many systems only need **not to update the UI with stale results**. This can be solved with a **generation/version token** on application state without pretending the transport was cancelled.

When you actually need to shed traffic and release connections:

- Track the original future and request state.
- Apply cancellation appropriate to the target JDK, then verify resource metrics.
- For streaming bodies, close/cancel the data source.
- Bound in-flight requests and execution duration.
- Use a server-side cancellation protocol if business logic truly must stop a remote job; HTTP future cancellation is not a job-cancellation protocol.

A UI "cancelled" state can display quickly while transport cleanup finishes later. That is normal behavior when a system operates correctly with bounded resources.

## 11. Managing Retries, Idempotency, and Correctness

If a request is interrupted while the server processes it, the client may observe one of these outcomes:

| Client observation | What may have happened on the server | Safe decision |
| --- | --- | --- |
| Future cancelled | Server never received, partially received, or already committed | Do not guess; use idempotency/status lookup |
| `TimeoutException` from `get(timeout)` | Network task may still be running, server may still be processing | Enforce deadline + separate cancel decision |
| `HttpTimeoutException` | HTTP request did not complete within limit | Still do not infer side effects never happened |
| `InterruptedException` on `send()` | Interruption timing is asynchronous relative to server commit | Do not blindly retry |
| `IOException` (connection reset) | Server may have processed it and lost the response path | Retry per policy and idempotency |
| HTTP status 500 | Server returned an error; state may be partially mutated | Read API contract and business logic |

For operations with side effects (orders, payments, resource creation), solutions typically need:

- A stable **idempotency key** for a single business operation across attempts.
- **Server deduplication** or verifiable transaction semantics; sending an `Idempotency-Key` header does nothing if the server ignores it.
- **Status lookup** by operation ID to resolve uncertain outcomes.
- Bounded retries with backoff and overall deadline; avoid retrying all errors.
- Replayable request body data must remain identical if an operation is resent.
- Sufficient observability to distinguish caller cancellation from downstream failures.

**Cancel is not rollback.** Stopping consumption of an HTTP response does not mean the server rolled back the transaction or stopped all tasks.

## 12. Lifecycle and Shutdown: Distinguishing JDK APIs

Since **Java 21**, `HttpClient` implements `AutoCloseable` and provides `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, and `isTerminated()`. These APIs **do not exist in Java 11**.

On Java 11, do not write `client.close()` or `client.shutdownNow()` expecting code to run. Instead:

- Reuse the client for requests sharing configuration.
- Stop accepting new work during application shutdown.
- Track in-flight futures, request timeouts, retries, and caller-owned body streams.
- Shut down executors **created and owned by the application**, only after dependent work is handled; `executor.shutdown()` is not an API that closes the entire HTTP client.
- Use separate mechanisms for shutdown deadlines and resource metrics.

On **JDK 21+**, you can call `client.shutdown()`, `client.awaitTermination(duration)`, and `shutdownNow()` as best effort per policy. However, an unread/uncancelled `InputStream` or `Publisher` body can prolong shutdown; `shutdownNow()` also does not guarantee all I/O halts instantaneously.

**Do not equate** shutting down a client (client-wide scope affecting many requests) with cancelling one future (single exchange/chain scope) or closing one response stream (single body scope).

## 13. Common Mistakes to Avoid

| Mistake | Problem | Correct approach |
| --- | --- | --- |
| Calling `future.cancel(true)` and assuming the request was never sent | Server may already have processed it | Treat cancellation as local result state; use idempotency/status lookup |
| Assuming Java 11 `cancel` guarantees aborting I/O | Java 11 Javadoc makes no such guarantee | Design version-aware logic; measure transport separately |
| Assuming JDK 21 behavior on `--release 11` | Wrong contract or fails to compile | Read Java SE 11 APIs and document newer behavior separately |
| Using `future.orTimeout` as a socket-closing API | Future can time out while I/O keeps running | Separate result timeout from transport cleanup |
| Letting `get(timeout)` expire and forgetting the root future | Request can keep running | Keep exchange reference and apply post-timeout policy |
| Cancelling only a dependent stage | Does not guarantee cancelling upstream exchange | Keep the future directly returned by `sendAsync` when requesting cancellation |
| Interrupting the thread that called `sendAsync` after it returned | Does not reliably control background I/O | Manage future/cancel token/body |
| Swallowing `InterruptedException` | Application fails to respond to shutdown | Propagate or restore interrupt flag |
| Treating `join()` like `get()` with checked interrupts | Waiting mechanics differ | Pick the wait API matching interruption requirements |
| Cancelling after receiving `InputStream` and abandoning the body | Future is complete while stream remains open | Read to EOF or close body stream |
| Cancelling a custom subscription and expecting mandatory terminal signals | `cancel` does not guarantee `onComplete`/`onError` | Manage cancellation state and cleanup independently |
| Treating HTTP 500 as a Flow `onError` | HTTP status may carry a complete body | Inspect status and body separately |
| Retrying POST after timeout without idempotency | Risks duplicate writes | Use server deduplication/operation IDs |
| Blocking for long in async callbacks | Increases latency and stalls executors | Offload heavy work, bound queues/concurrency |
| Calling `client.close()` in Java 11 | API does not exist | Manage client at app level in Java 11; JDK 21+ adds close |
| Treating `shutdownNow()` as an absolute guarantee | Tasks/memory/resources may still linger | Best effort + timeout + monitoring |

## 14. Implementation and Testing Checklist

Before deploying an asynchronous HTTP flow to production, verify:

1. **JDK version** used for compiling and running? Do cancellation docs describe transport cancellation attempts?
2. Is the **root future** from `sendAsync` retained so cancellation targets the right exchange?
3. Are connect, request, wait, and business **deadlines** clearly separated?
4. Is **interruption** on synchronous paths propagated or restored rather than swallowed?
5. Does `BodyHandler` return `String`, `InputStream`, `Stream<String>`, or `Publisher`? Who owns reading/closing/cancelling?
6. Could **side effects** on the server have occurred after caller cancellation? Are operation IDs/idempotency in place?
7. Do **async callbacks** block for long or buffer excessive memory?
8. Are **concurrent requests** and queues bounded to prevent resource pileup when upstream is slow?
9. Is **transport cancellation** actually observed via server logs, connection metrics, and end-to-end tests on HTTP/1.1 and HTTP/2?
10. Does **shutdown** stop new work and handle in-flight requests, body streams, and executors per ownership?

Scenarios to test: cancel before sending, while sending request body, after headers before reading body, while receiving a large body, after future completion, request timeout, thread interrupt during `send`, connection drop right as the server commits, HTTP 4xx/5xx responses, and concurrent requests. Verify business state **on the server**, not merely `future.isCancelled()`.

## 15. Self-Assessment Exercises

**Exercise 1.** In Java 11, `future.cancel(true)` is called and `future.isCancelled() == true`. Is it certain the server did not receive the request?

**Answer:** No. That is only the future's state. The Java 11 `java.net.http` Javadoc does not guarantee cancellation interrupts the underlying operation; the server may have received or processed the request.

**Exercise 2.** `future.get(2, TimeUnit.SECONDS)` throws `TimeoutException`. Is the future automatically cancelled?

**Answer:** No. That is the `get` waiter's timeout. The original future may remain incomplete and transport may still be running.

**Exercise 3.** Does `future.orTimeout(2, TimeUnit.SECONDS)` return a completely separate future while leaving the original running normally?

**Answer:** No. `orTimeout` returns **that exact future**, which completes exceptionally if the deadline arrives first. On Java 11 this still does not guarantee cancelling I/O.

**Exercise 4.** A `sendAsync(..., ofInputStream())` future completed, yet the application has not read the body stream. Is calling `future.cancel(true)` enough?

**Answer:** No. The future may already be complete, so `cancel` will not clean up the open body. You must read or close the `InputStream`, and manage the stream per response contract.

**Exercise 5.** Why is restoring the interrupt in `catch (InterruptedException ex)` important?

**Answer:** Waiting operations typically clear the interrupt flag when throwing. Restoring it lets upper orchestration layers observe the stop signal when the exception is not directly handled via termination.

**Exercise 6.** Newer JDKs describe resetting an HTTP/2 stream on cancel. Can you infer the server never ran the business logic?

**Answer:** No. The transport reset may arrive after the request was already processed. Cancellation is not rollback.

**Exercise 7.** A POST is retried after timeout with the same body, but the server does not support idempotency. Is that safe?

**Answer:** Not necessarily. The server may process both attempts. You need business policies, idempotency, or transaction status lookup rather than relying on HTTP cancellation.

## 16. Summary and Official Documentation

- On **Java 11**, future cancellation **carries no guarantee** of stopping HTTP transport; cancelling local results differs from cancelling network activity and undoing business effects.
- `Thread.interrupt` affects waiting threads; `send` can throw `InterruptedException`, yet the server may have received the request. With `get(timeout)`, wait timeouts do not automatically cancel the future.
- `CompletableFuture.orTimeout` completes **that exact future** on expiration, and **must not** be used as evidence that underlying I/O stopped.
- On **newer JDKs**, default `HttpClient` makes a **best-effort** attempt to cancel HTTP exchanges: HTTP/1.1 may close connections, HTTP/2 may reset streams; timing is unguaranteed and server rollback never happens automatically.
- Once a streaming body is handed to the caller, process/close `InputStream` or cancel the subscription; never use future state to guess whether the body finished downloading.
- High responsiveness requires combining deadlines, resource cleanup, concurrency limits, interrupt management, idempotency, observability, and JDK-appropriate shutdown.

**Still-applicable Oracle/Java SE sources:**

- [`java.net.http` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/package-summary.html) — explicitly notes `cancel` on returned futures may not interrupt the underlying operation.
- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`, `sendAsync`, request/response lifecycle.
- [`CompletableFuture` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — `cancel`, `get`, `join`, `orTimeout`, `completeOnTimeout`.
- [`HttpRequest.Builder` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request timeout.
- [`HttpClient` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — newer JDK describing attempts to cancel HTTP exchanges.
- [`HttpClient` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `cancel(true)`, interruption, and lifecycle APIs added in JDK 21.
- [`HttpClient` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html) — reference for APIs on modern JDKs.