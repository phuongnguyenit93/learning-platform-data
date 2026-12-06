# Managing dispose, onClose, and Proper Application Shutdown

An RSocket application must not only open connections and send requests; it must also manage the lifecycles of sockets, server listeners, and related resources. Without disposing at the right time, connections may continue holding event loops, buffers, subscriptions, or transport sockets after business components have stopped. Conversely, closing sockets too early can cancel in-flight requests and leave clients uncertain of final outcomes.

In RSocket Java, `dispose()` actively closes an RSocket or lifecycle-aware transport resource; `onClose()` provides a reactive signal when the resource has closed. These two APIs complement each other: one initiates closing, while the other lets you observe when termination happens. They do not replace request/stream lifecycle management, nor do they automatically implement graceful shutdown for the entire business application.

## 1. Lifecycle Layers in an RSocket Application

A realtime application has multiple resources with distinct lifecycles:

| Resource | Scope | Typical termination |
|---|---|---|
| Application context | Entire Spring Boot process | Context shutdown or JVM shutdown |
| Server listener | TCP/WebSocket port accepting new connections | Dispose/close server binding |
| RSocket connection | One session between client and server | `RSocket.dispose()` or transport closed |
| Interaction stream | One request-response, stream, or channel | Complete, error, or cancel |
| Publisher/subscription | One reactive pipeline | Complete, error, or cancel subscription |
| Auxiliary resources | Buffers, files, timers, connection pools, schedulers | Release/close/dispose by owner |

Do not treat these layers as a single object. A request can complete while the connection remains open to serve subsequent requests. A connection can close while the application context keeps running. When the server listener stops accepting new connections, existing sessions may need extra time to finish or be closed according to transport policy.

```mermaid
flowchart TD
    A[Application context] --> B[Server listener]
    A --> C[Outbound RSocket client]
    B --> D[Inbound RSocket connections]
    C --> E[Remote RSocket connection]
    D --> F[Interaction streams]
    E --> G[Interaction streams]
    F --> H[Reactive subscriptions]
    G --> I[Reactive subscriptions]
```

Good design clearly identifies who owns each resource, who is responsible for closing it, and which resources must terminate before others.

## 2. How Do `dispose()` and `onClose()` Differ?

In RSocket Java, these two operations have distinct meanings:

- **`dispose()`** requests that the resource be closed. For an RSocket connection, this actively terminates the socket and interactions bound to that connection according to implementation behavior.
- **`onClose()`** returns a `Mono<Void>` representing the resource's close signal. You can subscribe to or await this signal to perform follow-up cleanup or record state.
- **`isDisposed()`** indicates whether the resource is already in a disposed state, if the specific object exposes this API via the `Disposable` contract.

`onClose()` is not a per-request callback. It tracks the lifecycle of a socket or server binding. To track an individual request, observe that request's `Mono`/`Flux` with `doOnSuccess`, `doOnError`, `doFinally`, or corresponding tracing mechanisms.

Example with a connected RSocket client:

```java
import io.rsocket.RSocket;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;

RSocket socket = RSocketConnector.create()
    .connect(TcpClientTransport.create("localhost", 7000))
    .block();

socket.onClose()
    .doFinally(signal -> log.info("RSocket connection closed: {}", signal))
    .subscribe();

// When the component owning the socket needs to stop:
socket.dispose();
```

The example above uses `.block()` at the startup boundary of an illustrative program. Inside reactive request paths, never call `block()` to wait for a connection to close. Keep `onClose()` as a publisher and compose it into the application lifecycle.

`dispose()` is an active close action invoked by the owner. `onClose()` is the signal notifying that closing has occurred. Calling `onClose()` alone without any mechanism closing the resource will not free the socket by itself.

## 3. Managing the RSocket Client Lifecycle

When a client connects to a server, the `RSocket` object represents the logical connection and is used to invoke `requestResponse`, `requestStream`, `requestChannel`, `fireAndForget`, or `metadataPush`. The component that creates the connection should retain ownership of that object and dispose it when no longer needed.

An important principle is not creating a new RSocket connection per request when the application can reuse connections. Repeatedly creating and closing connections adds handshakes, transport allocations, and server load. Instead, manage connections at an appropriate scope, observe `onClose()` to detect connection termination, and perform reconnects per policy.

Example component managing a client socket:

```java
import jakarta.annotation.PreDestroy;
import io.rsocket.RSocket;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class RemoteRSocketClient {
    private final RSocket socket;

    public RemoteRSocketClient(RSocket socket) {
        this.socket = socket;
    }

    public Mono<StatusReply> getStatus(StatusQuery query) {
        return socket.requestResponse(encode(query))
            .map(this::decodeStatus);
    }

    @PreDestroy
    public void shutdown() {
        socket.dispose();
    }
}
```

This is an ownership example; the factory creating `RSocket` must supply the same instance to the component and ensure only one lifecycle owner is responsible for disposing it. If multiple services share a socket, do not let each service close the connection when that individual service stops. Place close ownership in the connection-managing bean or a higher-level owner.

In reactive applications, the `getStatus` method returns a `Mono` and does not block. Disposing the socket occurs only when the application context shuts down or the owner decides to close the connection. If reconnection is needed, the component must swap connections using a clear state-synchronization mechanism, avoiding multiple threads creating new sockets simultaneously and leaking old instances.

## 4. Observing `onClose()` to Know When a Connection Has Ended

You can register an observer on `onClose()` right after a connection is created:

```java
socket.onClose()
    .doOnSuccess(ignored -> log.info("Connection completed"))
    .doOnError(error -> log.warn("Connection closed with error", error))
    .doFinally(signal -> connectionRegistry.markClosed(connectionId))
    .subscribe();
```

This observer can update registries, metrics, or reconnect state. However, do not rely solely on `onClose()` to diagnose why the network dropped. Combine transport errors, keepalive timeouts, application status, and transport metrics to categorize causes.

`onClose()` also does not imply all prior requests succeeded. When a connection drops abruptly, pending requests may have indeterminate outcomes. For commands with side effects, use operation IDs/idempotency keys to query or safely resend per the business contract.

Do not register repeated observers on every request call. Each connection needs only one lifecycle observer; individual requests can have their own observers if timing or error handling is needed.

## 5. Managing the Server Binding Lifecycle

An RSocket server is typically bound to a transport such as TCP or WebSocket. The bind call returns a publisher producing a server binding; once bound, the binding keeps the listener active and provides a lifecycle handle to shut down the server.

Example standalone server using RSocket Java over TCP:

```java
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;

RSocketServer serverFactory = RSocketServer.create(acceptor);

var server = serverFactory
    .bind(TcpServerTransport.create("0.0.0.0", 7000))
    .block();

Runtime.getRuntime().addShutdownHook(
    new Thread(server::dispose, "rsocket-server-shutdown"));

try {
    server.onClose().block();
} finally {
    server.dispose();
}
```

This snippet fits standalone programs that must keep the process alive while the server binding is active. `bind(...)` creates the listener only when the publisher is subscribed; `.block()` here sits at the imperative bootstrap boundary. `onClose().block()` keeps the main thread waiting until the server finishes. When the application receives a shutdown signal, the binding is disposed and `finally` ensures cleanup.

In Spring Boot applications, you normally do not write such a wait loop manually. Let auto-configuration and `ApplicationContext` manage the server listener. If you manually create a server binding inside a bean, that bean must have a lifecycle callback closing the binding when the context stops. Do not manually spin up another server on the same port already configured by Spring Boot.

The server listener and already-accepted connections may have different shutdown behaviors depending on the transport implementation. Check the contract of your binding and test whether disposing the listener closes child connections immediately or only stops accepting new connections. If request draining is needed, perform it at the application layer before disposing the binding.

## 6. Shutting Down the Application in Order

A controlled shutdown process typically has these phases:

1. **Stop accepting new work:** mark the instance as not ready and stop accepting new connections or requests according to deployment and server mechanisms.
2. **Stop creating new requests:** internal clients stop issuing requests; job schedulers stop triggering new work.
3. **Drain in-flight work:** give active requests/streams a bounded window to complete.
4. **Cancel the remainder:** once the drain deadline expires, cancel remaining tasks per policy.
5. **Dispose connections and server bindings:** close sockets owned by the application.
6. **Close auxiliary resources:** application-created schedulers, timers, pools, files, and executors.
7. **Close the application context:** let the framework complete remaining shutdown callbacks.

```mermaid
flowchart TD
    A[Shutdown signal] --> B[Mark instance not ready]
    B --> C[Stop accepting new work]
    C --> D[Stop producers and schedulers]
    D --> E[Drain in-flight requests]
    E --> F{Drain deadline reached?}
    F -- No --> E
    F -- Yes --> G[Cancel remaining work]
    G --> H[Dispose RSocket clients and server binding]
    H --> I[Release pools, timers and executors]
    I --> J[Close application context]
```

This is a logical sequence; the exact callback order in Spring depends on the dependency graph and lifecycle phases. Resources created by a bean should be closed by that bean, or managed by a higher-level lifecycle owner with explicit ordering.

## 7. Graceful Shutdown Is Not Equivalent to dispose

`dispose()` is a resource-closing action. It does not by itself guarantee that all in-flight requests complete, all responses reach clients, or all side effects commit. Disposing immediately while requests are still running can terminate streams with transport errors or cancellations.

Graceful shutdown is an application-layer process: stop accepting new work, wait for in-flight work to finish within a bounded timeout, and only then close transports. For realtime systems, define policies separately for each interaction type:

| Interaction | Applicable shutdown policy |
|---|---|
| In-flight request-response | Allow completion within deadline; if exceeded, clients must handle indeterminate outcomes |
| Received fire-and-forget | Define when the server considers intake complete and ensure background work is durably persisted if required |
| Request-stream | Stop emitting new items, emit complete if possible, or cancel at deadline |
| Request-channel | Stop both directions per contract, signal completion/error, and release producers/consumers |
| Background jobs | Save checkpoints or operation state to resume after restart |

Do not keep a process alive indefinitely just because a stream never completes. Every long-lived stream must have a timeout, cancellation policy, or a way to hand work off to another session.

## 8. Using `@PreDestroy` and Spring Lifecycles

For a synchronous resource like `RSocket.dispose()`, `@PreDestroy` is a simple way to close when the bean is destroyed:

```java
import jakarta.annotation.PreDestroy;
import io.rsocket.RSocket;
import org.springframework.stereotype.Component;

@Component
public class RSocketConnectionOwner {
    private final RSocket socket;

    public RSocketConnectionOwner(RSocket socket) {
        this.socket = socket;
    }

    @PreDestroy
    public void shutdown() {
        socket.dispose();
    }
}
```

If shutdown requires multiple asynchronous steps or waiting for drain, use `SmartLifecycle`, `Lifecycle`, or Spring Boot's supported graceful shutdown mechanism. Pick a single lifecycle management location; do not dispose in `@PreDestroy` while also independently disposing in a separate shutdown hook without state synchronization.

A note on `@PreDestroy`: callbacks are typically resource-closing points, not places for unbounded long-running work. If you must await publisher completion, design an explicit shutdown timeout and ensure the deployment platform grants enough time before sending SIGKILL or terminating the process.

For Spring Boot auto-configured servers, prefer `ApplicationContext` lifecycle and graceful shutdown settings actually supported by the transport. Do not assume HTTP server graceful shutdown settings automatically apply to an RSocket TCP/WebSocket server. Verify the exact transport in use and do not manually close a framework-owned binding without good reason and clear understanding of bean ownership.

## 9. Distinguishing Closing a Connection from Closing a Stream

A single connection can carry many independent streams. Closing one stream should not close the entire connection unless the protocol and implementation require it.

| Event | Scope | Meaning |
|---|---|---|
| `COMPLETE` | Stream | Publisher finished normally |
| `ERROR` | Stream or connection depending on stream ID | Interaction terminated with an error in the corresponding scope |
| `CANCEL` | Stream | Consumer no longer needs data from that stream |
| `RSocket.dispose()` | Connection | Closes the logical socket and streams bound to that connection |
| Server binding dispose | Listener/transport binding | Stops the server according to the transport contract |
| Application context close | Entire application | Triggers bean shutdown lifecycles |

Do not call `socket.dispose()` merely because a single request emits an error. Handle the error on that request's `Mono`/`Flux` and keep the connection if it remains healthy. Conversely, once a connection is disposed, do not continue sending requests through the same instance; create a new connection according to your reconnect policy.

## 10. Avoiding Resource Leaks

Common lifecycle mistakes include:

- Creating a new RSocket connection for every request and forgetting to dispose it.
- Subscribing to `onClose()` repeatedly on every request and retaining unnecessary callbacks.
- Creating custom schedulers or executors without disposing them when the application stops.
- Holding `Payload`, `ByteBuf`, or `DataBuffer` after processing without releasing per the API contract.
- Using fire-and-forget `subscribe()` for background tasks without keeping a handle to cancel or observe errors.
- Failing to timeout long-lived streams or handle cancellation when clients leave.
- Closing a shared connection from a service that does not own it.

When using `Payload` or Netty reference-counted buffers, follow the ownership rules of your library version. Do not retain buffers beyond their permitted lifetime; if the API requires retain/release, pair them accurately. When using reactive operators, prefer APIs integrated with buffer lifecycles rather than copying or holding references arbitrarily.

## 11. Observing Close State and Shutdown Errors

Record the following metrics:

- Active server bindings and bind/dispose timestamps.
- Open RSocket connections, lifetimes, and close reasons.
- In-flight requests/streams when shutdown begins.
- Drain duration and requests cancelled when the deadline expires.
- Counts of dispose, reconnect, resume, and transport errors.
- Subscriptions, schedulers, or buffers still alive after the context has closed.

Logs should include connection ID or correlation ID, allowed remote endpoint info, lifecycle events, and termination reasons. Do not log tokens or sensitive payloads. `onClose()` can serve as the signal to update close metrics; detailed causes should come from transport errors or close statuses exposed by the implementation.

## 12. Testing dispose, onClose, and Shutdown

Lifecycle tests should verify actual behavior, not merely that a method was called:

1. Client connects successfully, calls `dispose()`, and verifies `onClose()` emits a completion signal.
2. Server binding is disposed and stops accepting new connections.
3. Connection is closed by peer or transport; the `onClose()` observer is triggered per contract.
4. A failing request does not dispose a shared connection.
5. Closing the application context disposes client sockets owned by beans.
6. Server stops accepting new work and drains in-flight requests within the deadline.
7. Requests exceeding the shutdown deadline are cancelled or marked indeterminate per contract.
8. Application-created schedulers, executors, and buffers are released.
9. Calling shutdown multiple times does not raise errors or cause harmful duplicate cleanup.
10. Reconnecting after shutdown creates a new instance; the old instance is no longer used.

You can use `StepVerifier` to verify `onClose()` publishers or lifecycle signals, and integration tests with TCP/WebSocket transports to verify sockets actually close. With Spring, create and close an `ApplicationContext` in tests to verify bean callbacks. For graceful shutdown, measure drain time and verify in-flight requests produce expected outcomes.

## 13. Design Rules

1. Clearly define the owner of every RSocket connection and server binding.
2. Use `dispose()` to actively close resources; use `onClose()` to observe close signals.
3. Observe `onClose()` once per connection; do not confuse it with per-request lifecycles.
4. Reuse connections within an appropriate scope; avoid creating connections per request unless necessary.
5. In Spring Boot, let `ApplicationContext` manage framework-created resources; self-created resources must have explicit shutdown callbacks.
6. Drain at the application layer before disposing if in-flight requests must finish.
7. Set a shutdown deadline; never wait on streams forever.
8. Distinguish stream complete/error/cancel from connection dispose and application shutdown.
9. Release schedulers, buffers, and auxiliary resources according to ownership.
10. Test normal shutdown, abrupt closure, drain timeouts, and post-shutdown reconnection.

Proper lifecycle management helps RSocket clients and servers release resources cleanly and prevents in-flight requests from being cut off unexpectedly. `dispose()` executes the close action, `onClose()` provides the termination signal, and graceful shutdown must be designed at the application level to stop accepting new work, drain active work, and close transports at the right moment.
