# Graceful Shutdown and Completing In-Flight Tasks

In the **Reactive Systems** chapter, this lesson presents how to shut down a reactive application while still giving in-flight requests and tasks an opportunity to complete. An application must not only stop accepting new work; it must also handle active Publishers, transactions, queue consumers, network connections, and schedulers in a controlled order.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides learners to: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. Practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Accordingly, shutdown must respect subscription lifecycles, completion signals, cancellation, and per-component time bounds.

## 1. Shutdown Is a Multi-Stage Process

When a process receives a stop signal such as SIGTERM, the application must execute several steps. If all executors, connection pools, or servers close immediately, in-flight requests can fail mid-execution. If it waits indefinitely, the process may never exit.

A controlled shutdown procedure typically includes:

1. **Stop accepting new work:** mark the instance unready in the orchestrator and stop accepting new requests or messages.
2. **Stop background work emitters:** instruct scheduled jobs, pollers, listeners, and producers to stop emitting additional work.
3. **Drain in-flight work:** wait for already started requests, message handlers, and pipelines to finish within a bounded time window.
4. **Close resources:** close transactions, cursors, connections, workers, and application-owned schedulers.
5. **Terminate the process:** finish shutdown before the deployment platform's deadline.

```mermaid
flowchart TD
    A["Receive stop signal"] --> B["Mark instance unready"]
    B --> C["Stop accepting new requests / messages"]
    C --> D["Stop producers and consumer intake"]
    D --> E["Drain in-flight requests and tasks"]
    E --> F{"Completed before deadline?"}
    F -->|Yes| G["Close connections, workers, schedulers"]
    F -->|No| H["Cancel remaining work and clean up"]
    G --> I["Terminate process"]
    H --> I
```

These stages require ordering. For instance, do not dispose a scheduler that a consumer relies on before the consumer has stopped intake and finished work that must be preserved.

## 2. Distinguishing Complete, Cancel, and Dispose

In Reactive Streams, these three concepts serve different roles:

- **Complete (`onComplete`):** the Publisher signals that the stream finished normally. The Subscriber receives emitted items followed by the completion signal.
- **Cancel:** the Subscriber requests stopping the subscription. The Publisher should stop emitting data and release resources where possible.
- **Dispose:** Reactor's API for canceling a subscription or releasing resources such as schedulers, workers, or server handles.

Graceful shutdown tries to let finite Publishers finish via `onComplete`. When the wait timeout expires, the application may have to cancel remaining subscriptions. Cancel is not equivalent to complete: downstream does not receive normal completion when a subscription is canceled.

For example, a consumer processing messages with `concatMap` can finish the current message and stop the emitter. Calling `dispose()` immediately on the subscription may abort the consumer mid-message. Therefore, use a separate intake-stop signal and reserve cancellation as the final step once the deadline expires.

## 3. Stop Accepting New Requests Before Draining

For Spring Boot WebFlux applications, enable graceful server shutdown:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
```

This configuration instructs the server to participate in Spring's shutdown lifecycle and grant active requests time to finish according to server mechanics. The timeout value must be tuned to actual processing durations and deployment environment deadlines.

In systems with a load balancer or orchestrator, mark the instance unready before stopping request acceptance. For example, flip the readiness probe to unready so the orchestrator stops routing new requests; afterward the process receives SIGTERM and begins shutdown.

Do not rely solely on readiness to guarantee zero new requests. Allow the HTTP server to perform graceful shutdown and handle active connections. For long-lived connections such as SSE or WebSockets, there may be no natural lifetime bound; explicitly define connection-closing rules and deadlines.

## 4. Stopping Producers and Consumers in Order

Message consumers and periodic jobs often create long-lived Publishers. During shutdown, stop ingesting new messages first, then wait for already received messages to finish processing.

Example of an event source controlled by a stop signal:

```java
Sinks.One<Boolean> stopSignal = Sinks.one();

Flux<Event> processing =
    eventSource
        .takeUntilOther(stopSignal.asMono())
        .concatMap(this::processEvent);
```

When the application needs to stop intake, emit the signal:

```java
stopSignal.tryEmitValue(true);
```

`takeUntilOther` terminates the source stream when the signal Publisher emits a value. `concatMap` processes sequentially; when the source completes, the currently running inner operation can finish before the downstream pipeline completes. Items already buffered inside operators may continue processing according to pipeline prefetch and cancellation behavior.

When you need to ensure all messages delivered by a broker finish processing, coordinate with the broker's API: pause or stop the consumer, wait for active handlers, ack/nack per contract, and then close the consumer. A signal inside Reactor does not by itself guarantee the broker stopped sending messages or recorded acknowledgements.

Queues must be bounded. If a consumer can receive unbounded data faster than it processes, shutdown draining will have no practical end point. Control prefetch, concurrency, pending message counts, and deadline-expiration behavior.

## 5. Waiting for Active Pipelines to Complete

A component can track running tasks and expose a Publisher representing the drain process. The example below illustrates a shutdown coordinator contract:

```java
Mono<Void> stopGracefully() {
    return stopAcceptingNewWork()
        .then(stopBackgroundProducers())
        .then(awaitInFlightTasks());
}
```

Each step returns `Mono<Void>` representing completion of asynchronous work. `then` advances to the next step only after the preceding Publisher completes normally. If a step emits an error, the chain stops at that error unless an explicit recovery policy is provided.

Do not create a drain Publisher and call `subscribe()` multiple times. Each subscription can re-trigger stop actions or initiate separate waits. Let one component own the shutdown coordinator and ensure shutdown executes exactly once.

For independent tasks that can run in parallel, combine Publishers with `Mono.when` or `whenDelayError` according to your error policy. Run them in parallel only when steps have no ordering dependencies and do not close resources another step still needs.

## 6. Setting a Deadline and Fallback Cleanup

Graceful shutdown must be time-bounded. If a request waits indefinitely on an external service or a consumer cannot finish, the process must transition to cancellation and cleanup.

```java
Mono<Void> shutdown =
    stopAcceptingNewWork()
        .then(stopBackgroundProducers())
        .then(awaitInFlightTasks())
        .timeout(Duration.ofSeconds(20))
        .onErrorResume(TimeoutException.class, error ->
            cancelRemainingTasks()
                .then(Mono.error(error))
        );
```

In this example, the entire graceful phase is capped at 20 seconds. If time runs out, the timeout cancels the waiting subscription and the recovery branch triggers cancellation of remaining tasks before propagating the error.

In production applications, `cancelRemainingTasks()` must be explicit and idempotent: calling it multiple times must not close resources in invalid states. Log counts of still-active requests, undrained consumers, or unreleased resources for post-shutdown investigation.

The application timeout must be shorter than the process termination deadline set by the orchestrator. If the orchestrator allows only 30 seconds, do not let individual application stages wait 30 seconds cumulatively before cleanup starts. Budget time for draining and cleanup, leaving margin for the process to exit cleanly.

## 7. Integrating Shutdown with the Spring Lifecycle

Spring provides lifecycle callbacks for components to manage start and stop timing. For tasks requiring asynchronous shutdown, `SmartLifecycle` provides `stop(Runnable callback)`; the callback notifies the container once the component has stopped.

Example component delegating shutdown to a coordinator:

```java
@Component
final class ReactiveWorkerLifecycle implements SmartLifecycle {

    private final ShutdownCoordinator coordinator;
    private volatile boolean running;

    ReactiveWorkerLifecycle(ShutdownCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Override
    public void start() {
        running = true;
    }

    @Override
    public void stop(Runnable callback) {
        coordinator.stopGracefully()
            .doFinally(signal -> {
                running = false;
                callback.run();
            })
            .subscribe(
                ignored -> {},
                error -> log.error("Worker shutdown failed", error)
            );
    }

    @Override
    public void stop() {
        stop(() -> {});
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return 0;
    }
}
```

This example illustrates wiring a shutdown Publisher into a lifecycle callback. In real applications, ensure the coordinator can execute at most once, errors are logged, and the callback is always invoked when the Publisher terminates. Choose the phase value according to component dependency relationships: components depending on another resource must stop before that resource is closed.

If the application uses Spring Boot and the server has graceful shutdown configured, let the container manage the server lifecycle. Do not manually close the server handle from another bean before active requests have drained.

## 8. Closing Transactions and Resources in Lifecycle Order

Reactive database operations typically run inside transactions bound to a subscription. When the pipeline completes normally, the transaction manager commits; when the pipeline errors or is canceled, the transaction manager performs rollback or cleanup per its contract.

During shutdown:

- Stop accepting new work before closing the connection factory.
- Give active transactions an opportunity to finish within the drain window.
- When the deadline expires, cancel subscriptions and let the transaction manager clean up.
- Do not close the connection pool while Publishers still need to acquire or release connections.
- For manually opened resources, use abstractions with cleanup on complete, error, and cancel.

Example using `usingWhen` to bind cleanup to Publisher lifecycle:

```java
Mono<Result> executeWithResource() {
    return Mono.usingWhen(
        resourceFactory.open(),
        resource -> performWork(resource),
        Resource::close,
        (resource, error) -> resource.close(),
        Resource::close
    );
}
```

Cleanup handlers run on normal completion, error, or cancellation. Thus, when shutdown cancels a subscription, the resource still gets a matching cleanup path. Ensure `close()` is safe when invoked across these different termination scenarios.

## 9. Disposing Schedulers and Shared Resources Last

Application-created schedulers should be disposed once their owning component has stopped work. For dedicated schedulers, you can use `disposeGracefully()` if supported by your Reactor version and when running tasks should finish according to scheduler policy:

```java
Mono<Void> closeWorkerResources() {
    return dedicatedScheduler.disposeGracefully();
}
```

Do not dispose a dedicated scheduler before pipelines depending on it have drained. Disposing too early can cause pending tasks to be rejected or canceled.

Shared schedulers such as `Schedulers.parallel()` and `Schedulers.boundedElastic()` are typically managed by Reactor. An individual service should not dispose them in its own shutdown callback because other components may still be using them. Stopping global Reactor resources—such as `Schedulers.shutdownNow()`—is appropriate only at the whole-application shutdown boundary when ownership and shutdown order are clearly established; never call it from individual beans or requests.

Similarly, shared connection pools, event loops, and clients should be closed by their owning component. If Spring Boot or the framework manages a resource's lifecycle, let the framework shut it down rather than closing it manually a second time.

## 10. Shutdown Hooks Do Not Replace Lifecycle Coordinators

A JVM shutdown hook can be used in standalone Java applications to detect when the process is terminating:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        log.info("JVM shutdown started");
        applicationShutdown.close();
    }, "application-shutdown")
);
```

A hook should only initiate a designed shutdown sequence. Do not place complex cleanup logic, blocking I/O, or scattered `subscribe()` calls directly inside the hook. With Spring, prefer lifecycle callbacks and container graceful shutdown to avoid two places closing the same resource.

If you must await a Publisher from a shutdown hook, block synchronously only on that dedicated shutdown thread, with an explicit deadline, and never block an event loop. Never call `block()` from callbacks running on request-processing threads. Also note that JVM shutdown hooks do not run in all situations: e.g., forced process kills or sudden host power loss give hooks no chance to execute.

## 11. Long-Lived Connections and Non-Terminating Tasks

Some Publishers are designed never to complete naturally:

- SSE or WebSocket sessions remain open until the client disconnects.
- `Flux.interval` emits ticks continuously.
- Queue consumers continue receiving messages until stopped.
- Event listeners observe events from external systems.

You cannot wait for these Publishers to complete naturally without an explicit stop signal. Design dedicated stop mechanisms: close listeners, pause consumers, emit stop signals, complete sinks, or close sessions. Then wait for in-flight processing to finish within a bounded time limit.

For SSE/WebSockets, decide whether clients receive a server-shutting-down event, how long before connections close, and which cursor clients use to reconnect. For queue consumers, decide whether unprocessed messages are retained, nacked, or returned to the queue. These decisions belong to business and broker contracts and cannot be solved merely by calling `dispose()`.

## 12. Testing Shutdown and Cancellation

A test should verify that a stop signal terminates long-lived Publishers:

```java
@Test
void stopSignalCompletesLongLivedPublisher() {
    Sinks.One<Boolean> stopSignal = Sinks.one();

    StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .takeUntilOther(stopSignal.asMono())
    )
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .then(() -> stopSignal.tryEmitValue(true))
        .verifyComplete();
}
```

The test uses virtual time to avoid real waiting. When the stop signal emits a value, the long-lived Publisher completes normally.

Beyond Publisher tests, integration tests for the lifecycle coordinator should verify:

- The instance transitions to unready before stopping the server.
- In-flight requests are allowed to complete within the drain window.
- New requests are rejected or no longer routed to the instance.
- Consumers stop ingesting new messages and finish running handlers.
- Timeouts trigger cancellation and cleanup.
- Application-owned schedulers, connection pools, and resources close exactly once.
- An error in one component does not prevent cleanup of other components.

You can test under load by sending long requests, sending a process stop signal, and observing requests complete, cancel, or time out according to policy. A unit test of `Mono<Void>` cannot replace verifying real server and orchestrator behavior.

## 13. Common Reactive Shutdown Mistakes

- **Disposing subscriptions immediately upon receiving SIGTERM.** This can abort in-flight requests and transactions before draining.
- **Stopping only the HTTP server while forgetting background consumers.** Pollers, listeners, and scheduled jobs may keep accepting work.
- **Waiting for infinite Publishers to complete naturally.** SSE, WebSockets, and intervals need explicit stop signals.
- **Omitting deadlines.** A hanging dependency can prevent the process from ever exiting.
- **Closing connection pools too early.** Active pipelines may fail to complete transactions.
- **Disposing shared schedulers from a single bean.** Other components may still depend on those schedulers.
- **Creating multiple shutdown subscriptions.** Invoking the coordinator repeatedly can close resources twice or cause race conditions.
- **Using shutdown hooks instead of lifecycle callbacks.** Hooks do not manage dependency ordering and do not run on forced kills.
- **Ignoring cancellation cleanup.** Cursors, files, connections, or message leases may be left unreleased.
- **Setting the application timeout equal to the orchestrator deadline.** Leaves no time for cleanup and process exit.

## 14. Practice Exercise

An order-processing service runs WebFlux and has three background components: a consumer reading messages from a broker, a publisher continuously emitting order-status events, and a scheduler running an aggregation task every minute. When deploying a new version, the platform sends SIGTERM and grants the process only a finite window to stop.

Design a shutdown coordinator meeting these requirements:

1. Mark the instance unready and stop accepting new requests.
2. Stop the poller/consumer from taking new messages while giving running handlers a chance to finish.
3. Emit a stop signal for the long-lived event stream.
4. Wait for active requests, message handlers, and transactions within a bounded drain window.
5. Upon deadline expiration, cancel remaining work and confirm resources are cleaned up.
6. Dispose dedicated schedulers after dependent tasks finish.
7. Let the framework manage the server and shared resources according to lifecycle order.
8. Log counts of completed, timed-out, and canceled tasks.

Write unit tests for the stop signal using `StepVerifier.withVirtualTime`, tests for timeout and cancellation, and an integration test simulating SIGTERM while requests and messages are in flight. Explain how the application's shutdown budget must fit inside the deployment platform's deadline.

A well-designed shutdown follows a clear sequence: stop accepting new work, stop emitters, drain active work, close resources by ownership, and forcibly cancel remaining tasks only when required by the deadline.
