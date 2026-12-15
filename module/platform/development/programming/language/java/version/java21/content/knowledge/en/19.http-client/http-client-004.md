# `shutdown`, `shutdownNow`, `awaitTermination`, and `isTerminated`

Starting in Java 21, `java.net.http.HttpClient` provides lifecycle management methods including `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, `isTerminated()`, and `close()`. These APIs let an application actively stop accepting new requests, wait for already-submitted exchanges to complete, or request an early stop when the application needs to terminate.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), manage the `HttpClient` lifecycle at the component or application level. A single client is typically reused across many requests to share configuration and connections. Therefore, do not call shutdown after every request; only close the client when the component that owns it stops operating.

## Why Does HttpClient Need a Lifecycle API?

`HttpClient` can manage resources and background work to perform HTTP exchanges, including asynchronous request handling, connection management, and internal tasks. Before Java 21, the public API focused on configuring the client and sending requests; Java 21 added lifecycle operations so applications can proactively end their use of a client.

Common scenarios requiring client shutdown:

- The application is shutting down and does not want to accept any more new requests.
- A service or component is being taken out of service and needs to wait for already-started HTTP exchanges to complete.
- A deployment or maintenance task needs to bound how long it waits for the client to stop.
- The application needs to request an early stop for active exchanges when the graceful shutdown period has expired.

`HttpClient` is designed to be reused across multiple requests. Creating a new client for every request forfeits configuration and connection reuse, and forces the application to manage more client lifecycles than necessary.

## Distinguishing the Four Main Methods

| Method | Meaning | Does it wait until completion? |
| --- | --- | --- |
| `shutdown()` | Begins an orderly shutdown; already-submitted requests have a chance to complete, new requests are not accepted | No; the method initiates the shutdown process |
| `shutdownNow()` | Requests an immediate stop of processing, including trying to stop active exchanges and ceasing to process pending work | Does not guarantee all running exchanges stop immediately |
| `awaitTermination(Duration)` | Waits up to the specified duration for the client to terminate after shutdown | Yes, within the time limit |
| `isTerminated()` | Checks whether the client has completed shutdown and all associated operations have finished | No; only checks current state |

`shutdown()` is appropriate for normal application shutdown paths. `shutdownNow()` is a stronger measure when a fast exit is required, though it remains a best-effort request for executing operations. `awaitTermination()` is used for bounded waiting; `isTerminated()` is used to observe status.

## `shutdown`: Stop Accepting New Requests and Let Submitted Requests Complete

`shutdown()` starts the orderly shutdown process. Requests already submitted to the client before shutdown are allowed to finish, while new requests are not accepted. This method does not wait for all exchanges to end; the application can follow up with `awaitTermination()`.

For example, a component sends an asynchronous request and then begins closing the client:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class GracefulHttpShutdown {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/health"))
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> response =
                client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

        response.whenComplete((result, error) -> {
            if (error != null) {
                System.err.println("HTTP exchange failed: " + error);
            } else {
                System.out.println("HTTP status: " + result.statusCode());
            }
        });

        // Do not send new requests after this point.
        client.shutdown();

        if (client.awaitTermination(Duration.ofSeconds(10))) {
            System.out.println("HTTP client has terminated");
        } else {
            System.out.println("Client still has active operations after wait timeout");
        }
    }
}
```

The request was submitted before `shutdown()`, so it belongs to the set of already-submitted operations and is allowed to complete. `awaitTermination()` waits up to 10 seconds for the client to terminate. This example illustrates the lifecycle; in a real application, register `CompletableFuture` result handling as soon as the request is submitted, and handle errors or cancellation rather than relying on a callback registered after the client has terminated.

Once shutdown starts, do not use the client to send new requests. Ensure the application's request-receiving layer has stopped generating new work before calling shutdown, avoiding races between new requests and client closing.

## `shutdownNow`: Requesting an Early Stop

`shutdownNow()` asks the client to stop processing as soon as possible. The client attempts to stop active exchanges and stops processing pending exchanges. This is a best-effort request; the method does not guarantee that every network operation or server-side processing ends immediately.

For example, the application's graceful shutdown time has expired and it needs to request an early stop:

```java
client.shutdown();

if (!client.awaitTermination(Duration.ofSeconds(10))) {
    client.shutdownNow();
}
```

Do not call `shutdownNow()` immediately at the start of application shutdown if there are still requests that need to finish, such as writing data or sending a final callback. Identify which requests can be canceled, which must complete, and the business consequences if the client stops mid-flight.

`shutdownNow()` also cannot retract a request that the server has already received and finished executing. Canceling an exchange locally on the client does not mean the server rolls back side effects. For requests with side effects such as payments or order creation, design appropriate idempotency keys, processing states, and reconciliation mechanisms.

## `awaitTermination(Duration)`: Waiting with an Explicit Deadline

`awaitTermination(Duration)` blocks the calling thread until one of the following conditions occurs:

- The client has terminated after a shutdown request.
- The supplied wait duration elapses.
- The waiting thread is interrupted.

The method returns `true` if the client has terminated, `false` if the wait timed out before the client finished, and throws `InterruptedException` if the calling thread is interrupted.

```java
import java.net.http.HttpClient;
import java.time.Duration;

static boolean waitForClient(HttpClient client) {
    try {
        return client.awaitTermination(Duration.ofSeconds(15));
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return false;
    }
}
```

The code above assumes `shutdown()` or `shutdownNow()` was called earlier. If the waiting thread is interrupted, restore the interrupt status so higher calling layers still recognize the stop request. Depending on application policy, the caller can then request `shutdownNow()` or record that shutdown was interrupted.

The wait duration should fit the application's shutdown budget. Do not use an unbounded wait inside a shutdown hook or orchestration flow if the deployment platform requires the process to exit within a fixed time window.

## `isTerminated`: Checking Whether the Client Has Completely Terminated

`isTerminated()` returns `true` when the client has been shut down and all related operations have finished. This method does not wait and does not initiate shutdown.

```java
import java.net.http.HttpClient;
import java.time.Duration;

static void waitUntilTerminated(HttpClient client) throws InterruptedException {
    client.shutdown();

    while (!client.isTerminated()) {
        if (!client.awaitTermination(Duration.ofSeconds(1))) {
            System.out.println("Waiting for HTTP exchanges to complete...");
        }
    }

    System.out.println("Client has terminated");
}
```

In real applications, it is usually better to make a single `awaitTermination()` call with an overall deadline rather than looping indefinitely. `isTerminated()` is suitable for checking status in health/diagnostic endpoints or after waiting has finished.

`isTerminated()` indicates completion only after a shutdown request. A normally running client is not considered terminated simply because it temporarily has no requests.

## Graceful Shutdown Procedure with a Deadline

A commonly used sequence during application shutdown:

1. Stop accepting new work at the server or HTTP-calling component layer.
2. Call `client.shutdown()` to stop accepting new requests and give already-submitted exchanges a chance to complete.
3. Call `awaitTermination(gracePeriod)` to wait within the graceful shutdown deadline.
4. If the deadline expires and the client has not terminated, call `client.shutdownNow()` to request an early stop.
5. Optionally wait a short additional period with `awaitTermination(forcePeriod)` and log if the client still has not finished.
6. Check `isTerminated()` to confirm the final status.

Example closing a client with two time windows:

```java
import java.net.http.HttpClient;
import java.time.Duration;

static void stopClient(HttpClient client) {
    client.shutdown();

    try {
        if (!client.awaitTermination(Duration.ofSeconds(20))) {
            client.shutdownNow();

            if (!client.awaitTermination(Duration.ofSeconds(5))) {
                System.err.println("HttpClient has not terminated after shutdownNow");
            }
        }
    } catch (InterruptedException e) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
    }

    if (client.isTerminated()) {
        System.out.println("HttpClient has stopped completely");
    }
}
```

This function illustrates the policy: wait 20 seconds for normal completion, then request an immediate stop and wait up to 5 more seconds. If the coordinating thread is interrupted, it requests `shutdownNow()` and restores the interrupt status. The application needs to decide how to report an error or proceed with shutdown if the client has still not terminated after the final deadline.

## `close` and try-with-resources

In Java 21, `HttpClient` implements `AutoCloseable`. You can use `close()` or try-with-resources when the client ownership scope has clear boundaries. `close()` performs an orderly shutdown and waits for operations to complete; therefore, closing the client can block the calling thread.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ShortLivedClient {
    static void run() throws Exception {
        try (HttpClient client = HttpClient.newHttpClient()) {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://example.com/"))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            System.out.println(response.statusCode());
        }
    }
}
```

This example fits when the client is used only within the scope of a task and the request completes before exiting the block. For a client shared across the whole application, do not place it in a per-request try-with-resources block; let the component owning the client close it when that component stops.

If you need explicit shutdown deadline control or want to handle the case where graceful shutdown does not finish separately, calling `shutdown()`, `awaitTermination()`, and `shutdownNow()` explicitly is more appropriate than relying solely on `close()`.

## Distinguishing `HttpClient` Lifecycle from `ExecutorService` Lifecycle

`HttpClient`'s method names closely resemble `ExecutorService`'s, but the two APIs manage two different kinds of resources:

| Aspect | `HttpClient` | `ExecutorService` |
| --- | --- | --- |
| Managed object | HTTP client and client-managed exchanges | Executor and submitted tasks |
| `shutdown()` | Stops accepting new requests, lets submitted requests finish | Stops accepting new tasks, lets submitted tasks continue |
| `shutdownNow()` | Requests stopping running exchanges and stops processing pending exchanges | Attempts to interrupt running tasks and returns unstarted tasks |
| `awaitTermination()` | Waits for the client to terminate | Waits for the executor to terminate |
| `isTerminated()` | Checks whether all client operations have finished | Checks whether the executor and all tasks have finished |

Do not apply assumptions about the return type or task list of `ExecutorService.shutdownNow()` to `HttpClient.shutdownNow()`. Read the API of the object actually being managed. `HttpClient.shutdownNow()` is a client lifecycle method, not a way to retrieve a list of pending `Runnable`s in an executor.

If creating `HttpClient` with a builder and supplying an application-owned executor, manage that executor's lifecycle under the application's own ownership contract. Do not assume shutting down `HttpClient` means the application has closed any executor or other resources provided by the application itself.

## Handling Asynchronous Requests During Shutdown

`sendAsync()` returns a `CompletableFuture` representing the result of an exchange. This future and the client's lifecycle state are related but not identical:

- `CompletableFuture` reports the outcome of a single specific request.
- `HttpClient.awaitTermination()` waits for all operations managed by the client to finish.
- `shutdown()` does not automatically mean every future has completed at the moment of the call.
- `shutdownNow()` may cause a running exchange to stop or a future to complete exceptionally; the application must handle `CompletionException`, cancellation, or corresponding errors.

Register result handling right after calling `sendAsync()`:

In the example below, `logger` is an application-provided logger.

```java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        logger.warn("HTTP exchange did not complete normally", error);
        return;
    }

    logger.info("HTTP status: {}", response.statusCode());
});
```

When the application begins shutting down, callbacks still need to handle errors and cancellation safely. Do not assume callbacks always succeed or that the server rolled back a request if the client exchange was canceled.

## Design Mistakes to Avoid

- **Shutting down the client after every request:** loses client reuse and prevents subsequent requests from using that client.
- **Calling `shutdownNow` immediately:** can cut off important exchanges, leaving business state unclear.
- **Not setting a deadline for `awaitTermination`:** can cause the shutdown process to drag beyond the deployment budget.
- **Confusing `isTerminated` with having no running requests:** a client that has not been shut down is not terminated.
- **Confusing `HttpClient` with `ExecutorService`:** the lifecycle APIs have similar names but manage different objects.
- **Ignoring interruption:** if the thread waiting on `awaitTermination` is interrupted, handle and restore the status according to application policy.
- **Assuming canceling an HTTP exchange rolls back the server side:** client-side cancellation does not reverse side effects that already occurred on a remote system.

## Adoption Workflow in a Java 21 Project

1. **Identify the `HttpClient` owner.** Does the client belong to the entire application, a service, or a short-scoped task?
2. **Reuse the client throughout its ownership lifecycle.** Do not create and shut down a client per request when a configured client can be shared.
3. **Stop generating new requests.** Close incoming traffic gates or stop request-sending components before calling shutdown.
4. **Initiate graceful shutdown.** Call `shutdown()` so already-submitted requests have a chance to finish.
5. **Wait within a deadline.** Use `awaitTermination(Duration)` according to the application's shutdown budget.
6. **Request an early stop if needed.** Call `shutdownNow()` when the graceful deadline expires and the risk of canceling exchanges is acceptable.
7. **Confirm status.** Use `isTerminated()` and log if the client has not finished after the final deadline.
8. **Handle interruption and async requests.** Restore interrupt status when appropriate, and handle errors/cancellation on `CompletableFuture`s.
9. **Close according to component lifecycle.** Use `close()`/try-with-resources when the ownership scope fits; avoid closing a shared client after every request.

The `HttpClient` lifecycle APIs in Java 21 help applications terminate HTTP clients in an orderly and bounded manner. `shutdown()` gives submitted requests a chance to complete; `shutdownNow()` requests an early stop; `awaitTermination()` waits for a bounded period; `isTerminated()` confirms the final state. Tie shutdown to the lifecycle of the component owning the client and clearly define how in-flight requests are handled when the application stops.
