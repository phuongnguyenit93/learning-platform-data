# Closing the Client in Proper Order During Application Graceful Shutdown

When an application shuts down in an orderly way, `HttpClient` must stay alive while in-flight request handlers may still call external services. You should start shutting down the client only after the application has stopped accepting new work and request handlers are no longer sending outbound requests.

Starting in Java 21, `HttpClient` implements `AutoCloseable` and provides `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, `isTerminated()`, and `close()`. These APIs let the application control stopping new requests, waiting for old requests to finish, and handling cases that exceed the expected shutdown window.

## 1. Graceful Shutdown Requires Application-Wide Coordination

`HttpClient.shutdown()` manages only the lifecycle of the client itself. It does not stop an inbound HTTP server, prevent controllers or workers from creating more application-level work, or wait for the application's request handlers to finish.

A safe shutdown sequence typically consists of:

1. **Stop accepting new work:** mark the instance as no longer taking traffic and stop accepting new connections or requests at the ingress, load balancer, or server.
2. **Drain in-flight requests:** let active handlers finish. During this phase, handlers may still need `HttpClient` to call external services.
3. **Stop generating outbound requests:** confirm no component can submit new requests through the client.
4. **Start `HttpClient` shutdown:** call `shutdown()` so the client stops accepting new requests and lets already-submitted requests proceed.
5. **Wait within a time budget:** call `awaitTermination(Duration)` to wait for client operations to complete.
6. **Handle timeout expiration:** if the client has not finished, call `shutdownNow()` as an emergency stop request and wait an additional bounded period.
7. **Record the outcome:** if the client still has not terminated, emit logs/metrics and let the application-level shutdown coordinator decide the next step.

Crucially, do not close the client as soon as ingress begins stopping. Draining handlers may still need the client to complete their business logic. Conversely, closing the client before stopping outbound request creation can cause new calls to fail while request handlers are still running.

## 2. Distinguishing `shutdown()` and `close()`

The lifecycle methods of `HttpClient` serve different purposes:

| Method | Behavior | Does it wait? |
|---|---|---|
| shutdown() | Initiates an orderly shutdown; requests already submitted via send() or sendAsync() are allowed to complete; rejects new requests | No |
| awaitTermination(duration) | Waits for operations needed to complete requests after shutdown | Yes, up to duration |
| shutdownNow() | Attempts to initiate an immediate shutdown; the implementation may try to interrupt running operations | No |
| isTerminated() | Checks whether all operations have completed after shutdown | No |
| close() | Initiates an orderly shutdown and waits for the client to terminate | Yes, accepts no caller-supplied timeout |

`shutdown()` fits when the application needs to manage its own time budget and decide when to escalate to an emergency stop. `close()` fits when the owner wants to close the client and wait for all operations to finish without writing a wait loop itself.

Do not treat `shutdown()` as a sign that the client has finished closing. After this call, older requests may still be running. Only when `isTerminated()` returns `true` do you know all operations have finished after shutdown.

`isTerminated()` does not return `true` before `shutdown()` or `shutdownNow()` is called. Once the client has shut down, new `send()` calls will fail, and new `sendAsync()` calls will complete exceptionally. Therefore, the application must prevent submitting new requests before initiating shutdown.

## 3. Application-Level Sequence

The following example shows the ordering between ingress, the request-handling executor, and `HttpClient`. `stopAcceptingRequests()` is an operation belonging to the application's server or framework:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

final class ApplicationLifecycle {
    private final ExecutorService requestHandlers;
    private final HttpClient httpClient;

    ApplicationLifecycle(
            ExecutorService requestHandlers,
            HttpClient httpClient
    ) {
        this.requestHandlers = requestHandlers;
        this.httpClient = httpClient;
    }

    void stop() throws InterruptedException {
        stopAcceptingRequests();

        requestHandlers.shutdown();
        if (!requestHandlers.awaitTermination(20, TimeUnit.SECONDS)) {
            requestHandlers.shutdownNow();
            if (!requestHandlers.awaitTermination(5, TimeUnit.SECONDS)) {
                // Handlers may still be using HttpClient.
                // Do not close the client at this step yet.
                reportHandlersStillRunning();
                throw new IllegalStateException(
                        "Request handlers remain active; HttpClient is still open"
                );
            }
        }

        shutdownHttpClient(httpClient);
    }

    private void stopAcceptingRequests() {
        // Call the application's API to stop ingress or server.
    }

    private void reportHandlersStillRunning() {
        // Emit logs/metrics and let the lifecycle coordinator continue handling.
    }

    private void shutdownHttpClient(HttpClient client)
            throws InterruptedException {
        client.shutdown();
        if (!client.awaitTermination(Duration.ofSeconds(20))) {
            client.shutdownNow();
            if (!client.awaitTermination(Duration.ofSeconds(5))) {
                reportHttpClientStillRunning();
            }
        }
    }

    private void reportHttpClientStillRunning() {
        // Record that the client did not finish within the time budget.
    }
}
~~~

This example illustrates the coordination sequence, not a complete server. In a real application, wire `stopAcceptingRequests()` to the web server or framework lifecycle API. If handlers do not finish after being asked to stop, never assume they will no longer call the client; the owner must have an explicit policy for remaining live tasks before closing the client.

The wait durations in the example are illustrative only. Set budgets aligned with the graceful shutdown window allowed by your deployment platform, container orchestrator, or service manager.

The total budget must account for stopping ingress, draining handlers, and draining `HttpClient`. If each phase uses its own full maximum timeout, total shutdown time may exceed the process deadline granted by the platform.

## 4. Shutting Down `HttpClient` Within a Time Budget

A small helper can express the two phases clearly: orderly shutdown and an emergency stop request upon timeout:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

static boolean stopHttpClient(
        HttpClient client,
        Duration gracefulTimeout,
        Duration forcedTimeout
) throws InterruptedException {
    client.shutdown();

    if (client.awaitTermination(gracefulTimeout)) {
        return true;
    }

    client.shutdownNow();
    return client.awaitTermination(forcedTimeout);
}
~~~

Return values:

- true: the client terminated within the wait period.
- false: the client still had not terminated after both the graceful wait and the wait following shutdownNow().

`awaitTermination()` returns `false` when the duration expires before the client finishes. A duration less than or equal to zero checks current status without waiting.

`shutdownNow()` is best-effort. The API does not guarantee that running operations will finish, nor that code waiting on those operations will always be notified. Therefore, a `false` return after the final wait must be treated as not yet stopped, never reported as a successful shutdown.

## 5. Handling Interruption During Shutdown

`awaitTermination(Duration)` throws `InterruptedException` if the waiting thread is interrupted. The lifecycle layer must define a policy when receiving interruption: escalate to an emergency stop, record that stopping was interrupted, and preserve the interrupt status when returning control to the caller.

Example:

~~~java
static boolean stopHttpClient(
        HttpClient client,
        Duration gracefulTimeout,
        Duration forcedTimeout
) throws InterruptedException {
    client.shutdown();

    try {
        if (client.awaitTermination(gracefulTimeout)) {
            return true;
        }

        client.shutdownNow();
        return client.awaitTermination(forcedTimeout);
    } catch (InterruptedException interrupted) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
~~~

This snippet proactively sends an emergency stop request when the coordinating thread is interrupted, then restores the interrupt status and propagates the exception upward. It does not keep waiting after interruption; the higher-level lifecycle coordinator decides how to conclude the process.

`close()` has a different interruption policy: if interrupted while waiting, it may call `shutdownNow()`, continue waiting until executing operations finish, and restore the interrupt status before returning. Consequently, `close()` can keep blocking after being interrupted. If you need to bound the wait time, control it with `shutdown()` and `awaitTermination(Duration)`.

## 6. Do Not Forget Streaming Response Bodies

`HttpClient` considers a request complete only when all operations needed for the request have finished, including response body delivery. An unconsumed or unclosed response stream can leave an orderly shutdown waiting indefinitely.

Cases that must be managed:

- BodyHandlers.ofInputStream(): read the stream to completion or close the InputStream.
- BodyHandlers.ofLines(): close Stream<String> after use.
- BodyHandlers.ofPublisher(): the subscriber must request data or cancel the subscription.
- Custom BodySubscriber: continue requesting data until onComplete/onError, or cancel the subscription when no longer needed.

Example with `InputStream`:

~~~java
HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    Files.copy(body, destination);
}
~~~

If the application forgets a stream, publisher, or subscription, the request may remain incomplete. In that situation `awaitTermination()` may time out even though ingress has stopped and no request handlers remain active.

## 7. Managing In-Flight Asynchronous Requests

With `sendAsync()`, retain references to `CompletableFuture`s or a tracking structure for active requests. This lets the lifecycle coordinator know how many outbound requests remain, which have completed, and which should be canceled according to application policy.

Example of tracking futures:

~~~java
Set<CompletableFuture<?>> inFlight = ConcurrentHashMap.newKeySet();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

inFlight.add(future);
future.whenComplete((response, error) -> inFlight.remove(future));
~~~

When beginning to drain:

1. Stop creating new futures.
2. Wait for existing futures to complete within the time budget.
3. If the deadline expires, cancel requests that business rules permit canceling.
4. Start HttpClient.shutdown() and wait for the client to terminate.

Futures returned by the JDK implementation support cancellation; `cancel(true)` attempts to cancel the HTTP exchange and release resources early. However, cancellation is best-effort and its effect on connections depends on HTTP version, exchange state, and implementation. Do not use calling `cancel()` as proof that the request has ended; continue tracking completion and client status.

Ensure all background work is tracked. If a handler launches detached tasks or callbacks that can send additional requests after the handler returns, waiting on the handler executor alone is insufficient to prove no new outbound requests will be created.

## 8. Why Does Shutdown Order Matter?

Two common ordering mistakes:

| Wrong Order | Possible Consequence | How to Reorganize |
|---|---|---|
| Calling HttpClient.shutdown() before stopping inbound application requests | New handlers may call the client after it stopped accepting requests | Stop ingress and prevent new work creation first |
| Closing the client before running handlers finish | Draining handlers lose the ability to call external services | Wait for handlers to complete or be canceled and confirm no more requests are submitted |
| Calling only shutdown() and then exiting the process | In-flight requests may not have finished yet | Wait with awaitTermination() within the time budget |
| Calling close() on a shutdown path with a strict deadline | close() may wait longer than the desired budget | Use shutdown() and awaitTermination(Duration) |
| Forgetting to close response streams | Requests remain incomplete and the client may not terminate | Read completely, close, or cancel the body/subscription |

Graceful shutdown is a coordinated workflow across ingress, request handlers, outbound requests, and resources. `HttpClient` controls only the outbound requests it directly manages.

## 9. Shared `HttpClient` and Ownership

In long-running services, it is usually best to reuse one `HttpClient` for multiple requests sharing the same configuration. The component that creates or owns the client is responsible for closing it at the end of its lifecycle.

Components that merely borrow the client should not call `shutdown()` or `close()` after a single request. If one component closes a shared client, other components may still have unfinished requests or need to send new requests.

Consolidate closing the client into a single lifecycle coordinator or resource-owning component. Do not rely on the execution order of multiple independent shutdown hooks to coordinate ingress, handler executors, and the HTTP client; invoke them in an explicit order within the same application shutdown flow.

## 10. Differences Between the JDK Implementation and Custom Subclasses

`HttpClient` is an abstract class. Instances created with `HttpClient.newHttpClient()` or `HttpClient.newBuilder().build()` use the JDK's built-in implementation, which overrides the lifecycle methods to provide best-effort behavior.

The default implementations on the base class do not guarantee real shutdown: for example, default `shutdown()` does nothing, default `shutdownNow()` calls `shutdown()`, default `awaitTermination()` validates arguments and returns `true`, and default `isTerminated()` returns `false`. If you write a custom subclass, you must override the lifecycle methods to implement an appropriate contract.

Most applications should use the JDK-provided implementation rather than subclassing `HttpClient`. When relying on connection pool and background resource release, verify the behavior of the actual implementation.

## 11. Graceful Shutdown Checklist

- [ ] Stop accepting new requests at ingress before shutting down the HTTP client.
- [ ] Prevent new work creation and drain existing request handlers.
- [ ] Only shut down the client once handlers can no longer submit new outbound requests.
- [ ] Call HttpClient.shutdown() to begin an orderly shutdown.
- [ ] Wait using awaitTermination(Duration) within the application's time budget.
- [ ] If the deadline expires, call shutdownNow() and wait an additional finite period.
- [ ] If still not terminated, record the state and do not report a successful shutdown.
- [ ] Close/consume response streams and manage publishers/subscribers.
- [ ] Track in-flight CompletableFuture instances and selectively cancel when deadlines require.
- [ ] Preserve interrupt status and propagate interruption according to the lifecycle coordinator's policy.
- [ ] Let the proper owning component be responsible for closing the client.

## References

- [Oracle Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle JDK 21 Release Notes — HttpClient lifecycle methods](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Oracle Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
