# Cancelling Subscriptions on Timeout, HTTP Request, or Application Lifecycle

A reactive subscription can outlive the period during which the consumer still needs data. A user leaving a page, an HTTP connection closing, an operation exceeding a deadline, or an application beginning to shut down can all make continuing to emit data wasteful. Reactive Streams provides a cancellation mechanism through Subscription.cancel(); Reactor extends this management with Disposable, timeout operators, and lifecycle hooks.

Subscription cancellation is part of data stream design. It helps stop work that is no longer needed, release resources, and avoid continuing to call downstream services. To use it properly, distinguish cancellation from normal completion and errors, understand how timeouts affect upstream, and tie cancellation to the request or application lifecycle.

## 1. Cancellation in Reactive Streams

When a subscriber receives onSubscribe(subscription), it can call request(n) to ask for data or cancel() to ask to stop the subscription. request controls how many elements are allowed to be emitted; cancel indicates that the subscriber no longer wants to receive further data from that subscription.

Cancellation is a control signal traveling from the subscriber to the publisher. It is not a terminal signal sent from the publisher to the subscriber. Therefore, after a subscriber calls cancel():

- The publisher must honor the request and eventually stop emitting signals to that subscriber.
- The publisher does not need to send onComplete to confirm the cancellation.
- The publisher does not send onError merely because the subscriber cancelled.
- The subscriber does not receive an onCancelled callback in the Reactive Streams contract.
- Associated resources and tasks must be cleaned up according to the publisher's or application's mechanism.

A subscription can terminate only once via onComplete or onError when terminating through the signal stream. Cancellation is a different stopping path: the subscriber proactively asks the publisher to stop. Calling cancel multiple times must be safe; repeated calls must not reactivate the subscription.

Cancellation is asynchronous. At the moment cancel() is called, a signal or operation may already be in flight. Therefore, do not assume all work stops instantaneously on that exact line of code. The publisher must stop emitting further after handling the cancellation request, and the application must design tasks and cleanup to tolerate in-progress execution.

## 2. Distinguishing Cancellation, Completion, and Error

The three common termination cases have different meanings:

| Case | Cause | What the downstream subscriber observes |
|---|---|---|
| Completion | Publisher finishes emitting data normally | onComplete |
| Error | Publisher cannot continue the normal stream | onError(error) |
| Cancellation | Subscriber no longer wants to receive data | No new terminal signal solely to confirm cancel |

For example, a Flux that reads through an entire list calls onComplete. A Flux that encounters a query error calls onError. If a user closes the screen and the subscriber calls cancel(), the publisher is asked to stop; there is no artificial onComplete merely to indicate the user left.

In Reactor, you can observe the difference using doFinally:

    import reactor.core.publisher.Flux;
    import reactor.core.publisher.SignalType;

    Flux<Integer> source = Flux.range(1, 100)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                log.info("Subscription was cancelled");
            } else if (signal == SignalType.ON_COMPLETE) {
                log.info("Subscription completed");
            } else if (signal == SignalType.ON_ERROR) {
                log.warn("Subscription failed");
            }
        });

doFinally is invoked when the pipeline ends by complete, error, or cancel. It is suitable for recording metrics, logging, and performing short synchronous actions. If you need to release resources asynchronously or guarantee resource closure per termination branch, use a dedicated resource management mechanism such as usingWhen.

## 3. Cancelling on Timeout

A request can take too long because a dependent service is slow, network connectivity is unstable, or a data source stops emitting. If the consumer waits indefinitely, the request can hold resources, occupy slots in connection pools, and increase latency for other work.

In Reactor, timeout places a time limit on waiting for signals. If the deadline expires before the source emits the next signal, the timeout operator cancels upstream and emits a TimeoutException downstream. For Mono, this usually means the source did not emit a result within the specified duration. For Flux, timeout can apply to the wait time for the first signal and the interval between subsequent signals.

Example setting a deadline for a WebClient call:

    import java.time.Duration;
    import java.util.concurrent.TimeoutException;
    import reactor.core.publisher.Mono;

    Mono<Profile> profile =
        webClient.get()
            .uri("/profiles/{id}", profileId)
            .retrieve()
            .bodyToMono(Profile.class)
            .timeout(Duration.ofSeconds(2))
            .onErrorResume(
                TimeoutException.class,
                error -> loadCachedProfile(profileId)
            );

If the service does not return a result within two seconds, timeout requests cancellation of the upstream source. Downstream receives a timeout error; onErrorResume then converts the error into a publisher that fetches cached data. The final subscriber can receive the cached profile and complete normally. Fallback does not keep the original request running.

A fallback can also be provided directly to timeout:

    Mono<Profile> profile =
        loadProfile(profileId)
            .timeout(
                Duration.ofSeconds(2),
                loadCachedProfile(profileId)
            );

Both approaches express the same intent: if the primary source fails to meet the deadline, switch to a fallback result. Choose fallbacks according to business semantics; do not turn every timeout into synthetic data if doing so could corrupt business state.

### 3.1. timeout Differs from take(Duration)

Not every time limit should become an error. Reactor provides the take(Duration) operator to retain data only within a time window and then end the stream with onComplete. Once the duration elapses, the operator stops upstream because downstream has received enough data for that time window.

Example:

    Flux<Event> recentEvents =
        eventSource.events()
            .take(Duration.ofSeconds(10));

After ten seconds, recentEvents completes normally and the upstream source is asked to stop. By contrast, timeout(Duration) signals an error when the wait deadline for a signal is exceeded. Choose according to intent:

- Use timeout when a result must arrive within a deadline, otherwise it is an error condition or requires a fallback.
- Use take(Duration) when you only want to collect data over a time window and then complete normally.

### 3.2. Pipeline Timeouts and HTTP-Layer Timeouts

The timeout operator applies to publisher signals. An HTTP client or connector can also have separate limits for connection time, response wait time, or read time. These limits protect different stages of networking.

A network-layer timeout can fail an HTTP request; a reactive-layer timeout can cancel a publisher waiting for a result. In real applications, design these limits consistently with business deadlines and avoid setting an overall timeout far longer than what the caller tolerates.

## 4. Cancelling When an HTTP Request Is No Longer Needed

In a Spring WebFlux application, a controller can return a Mono or Flux so the framework subscribes and writes the result to the HTTP response. If the client closes the connection or stops receiving the response, the server can detect that data transmission was aborted and cancellation is propagated into the reactive pipeline serving that request.

Example of an endpoint returning an event stream:

    import reactor.core.publisher.Flux;
    import reactor.core.publisher.SignalType;
    import org.springframework.web.bind.annotation.GetMapping;
    import org.springframework.web.bind.annotation.RestController;

    @RestController
    class EventController {
        private final EventService eventService;

        EventController(EventService eventService) {
            this.eventService = eventService;
        }

        @GetMapping(value = "/events", produces = "text/event-stream")
        Flux<Event> events() {
            return eventService.streamEvents()
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        log.info("HTTP event stream was cancelled");
                    }
                });
        }
    }

The controller returns the publisher directly to the framework. When the client disconnects while the response is being written, the framework and connector can cancel the response stream subscription; cancellation propagates backward through operators to the source if the source supports it. The doFinally hook helps observe that case for logging or updating metrics.

For outbound HTTP calls via WebClient, cancellation is equally important. If the calling request is cancelled or times out, the WebClient pipeline no longer needs the response and the connector can cancel the corresponding network operation. This avoids continuing to consume connections and process a response nobody is using anymore.

Do not call subscribe() manually inside a controller merely to start work and then return a different value. When detaching a subscription from the publisher managed by the framework, cancellation of the HTTP request no longer automatically controls that independent subscription. If work must continue after the client disconnects, put it into a background processing mechanism with explicit lifecycle and persistence, such as a queue or outbox.

### 4.1. Cancellation Does Not Guarantee Business Work Is Reversed

A client disconnecting only means the client is no longer receiving the response. It does not automatically roll back committed transactions, unsend messages already published to a broker, or reverse external service calls that have already completed.

For instance, an order-creation request may have already written the order to the database before the connection closed. Cancelling the response does not mean the order is deleted. If business logic requires the work to finish after the client leaves, persist the work durably and provide a way to query status in another request.

Conversely, if work only serves the current response, such as querying suggestions or streaming temporary events, cancellation should propagate to the source to stop queries or unregister listeners whenever possible.

## 5. Cancelling on Application Lifecycle

A background subscription can outlive a single HTTP request. For example, a component subscribes to events from a message broker, watches configuration changes, or listens to a continuous data source. When the application shuts down, these subscriptions must be disposed to stop receiving data and release resources.

Reactor provides Disposable from subscribe overloads. Calling dispose() on a Disposable cancels the corresponding subscription. Multiple subscriptions can be stored in a Disposable.Composite to manage them under a shared lifecycle:

    import jakarta.annotation.PreDestroy;
    import reactor.core.Disposable;
    import reactor.core.Disposables;

    class EventMonitor {
        private final Disposable.Composite subscriptions =
            Disposables.composite();

        void start() {
            Disposable subscription =
                eventSource.events()
                    .subscribe(
                        this::handleEvent,
                        error -> log.error("Event stream failed", error)
                    );

            subscriptions.add(subscription);
        }

        @PreDestroy
        void stop() {
            subscriptions.dispose();
        }
    }

When the component is destroyed during shutdown, the stop method disposes the composite and cancels the registered subscriptions. Composite also allows managing a collection of subscriptions in one place rather than leaving them uncontrolled.

In a Spring application, bind subscription startup and shutdown to the bean lifecycle, such as SmartLifecycle or @PostConstruct/@PreDestroy depending on requirements. When using SmartLifecycle, coordinate the shutdown order among consumers, broker connections, and the resources consumers depend on.

### 5.1. Cancelling When a Component Is No Longer Active

A component can be disabled while the application is still running, such as when an administrator turns off a feature or a tenant is paused. Keeping the subscription active in that case continues receiving data even though nothing uses it anymore.

Store the Disposable in the component owning the subscription and call dispose when the state transitions to inactive. If it needs to be re-enabled, create a new subscription under the new lifecycle. Do not reuse a disposed subscription as though it could resume from its previous position.

When there are multiple independent sources, you can store individual Disposables to cancel separately or use a Composite to cancel the whole group. Subscription ownership must be clear: the component that creates a subscription is responsible for stopping it, unless ownership has been explicitly transferred.

## 6. Cleaning Up Resources When a Subscription Is Cancelled

A pipeline can hold file handles, connections, cursors, listeners, or external resources. When cancellation occurs, resources must be released to prevent leaks.

### 6.1. doOnCancel and doFinally

doOnCancel runs an action when a cancellation request arrives. It is suitable for a short action such as recording a metric or signaling another component to stop. doFinally observes complete, error, and cancel alike; the callback receives SignalType to distinguish the termination cause.

    Flux<Data> data =
        remoteFeed()
            .doOnCancel(() -> log.info("Stopping remote feed"))
            .doFinally(signal -> metrics.recordTermination(signal));

Do not use these synchronous callbacks to execute a long asynchronous cleanup procedure. If a resource needs to be closed via a publisher, use usingWhen to define separate cleanup paths for completion, error, and cancellation.

### 6.2. usingWhen for Asynchronous Resources

usingWhen manages a resource allocated by a publisher and selects the cleanup publisher depending on how the stream terminates. The following example illustrates a connection opened asynchronously, used for a query, and then closed on completion, error, or cancellation:

    Mono<Result> result =
        Mono.usingWhen(
            connectionFactory.create(),
            connection -> connection.query("select status"),
            connection -> connection.close(),
            (connection, error) -> connection.close(),
            connection -> connection.close()
        );

In this example, the three cleanup functions correspond to complete, error, and cancel. If the connection-closing API returns Mono<Void>, these functions can be used directly. In real applications, handle errors during cleanup as well and choose an appropriate policy if resource closure fails.

If a resource is created outside the pipeline and not registered with a lifecycle management mechanism, cancellation may not know how to release it. Create and own resources inside using/usingWhen or attach an explicit cleanup callback to the subscription.

## 7. Limits of Cancellation with Blocking Tasks

Cancellation works best when the source and operators cooperate with it. An asynchronous I/O call can be cancelled through the connector; a custom publisher can stop its producer upon receiving cancel. However, a self-running blocking piece of code does not necessarily stop immediately just because the subscription was disposed.

For example, if a function runs a long computation loop without checking cancellation state, cancelling the subscription cannot automatically make the business logic stop safely. Similarly, a synchronous JDBC library may not support query cancellation in the way the pipeline expects.

For application-managed tasks:

- Use APIs that support cancellation or timeouts when available.
- For computation loops, check a stop flag at safe points.
- For blocking tasks, clearly determine the library's interrupt/cancel capability and handle interruption properly.
- Do not assume dispose always reverses side effects that have already occurred.
- Place timeouts at the appropriate layer and ensure resources are closed in all branches.

Moving blocking tasks to Schedulers.boundedElastic() prevents blocking the event loop, but by itself does not turn a blocking library into a fully cancellable API. You still need to understand the cancellation behavior of the called library.

## 8. How Cancellation and Backpressure Work Together

Backpressure and cancellation are both control mechanisms from the subscriber to the publisher, but they serve different goals:

| Mechanism | Effect |
|---|---|
| request(n) | Allows emitting at most n more elements |
| Not requesting more | Temporarily grants no more demand; the subscription may still remain active |
| cancel() | Requests ending data emission for the subscription |
| dispose() in Reactor | Cancels the subscription through the Disposable handle |
| timeout(Duration) | On expiration, cancels upstream and emits a timeout error or uses fallback |

If a consumer is merely busy processing, it can stop requesting more to apply backpressure. If the consumer is no longer interested in the stream, it should cancel. Do not use cancellation as a way to pause, because a cancelled subscription cannot be resumed; to receive data again, a new subscription must be created and a way to restore reading position determined if needed.

## 9. Testing Cancellation

StepVerifier supports testing cancellation via thenCancel(). It can be combined with doOnCancel to verify that the source received the cancellation request:

    import java.util.concurrent.atomic.AtomicBoolean;
    import reactor.core.publisher.Flux;
    import reactor.test.StepVerifier;

    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<Long> source =
        Flux.<Long>never()
            .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source)
        .thenCancel()
        .verify();

    assert cancelled.get();

Flux.never() emits no data and does not terminate on its own. StepVerifier cancels the subscription; doOnCancel records it. In actual JUnit tests, use the test library's assertions instead of Java assert if the runtime configuration does not enable assertions.

Timeouts can be tested with virtual time to avoid real waiting:

    import java.time.Duration;
    import reactor.core.publisher.Mono;
    import reactor.test.StepVerifier;

    StepVerifier.withVirtualTime(
            () -> Mono.<String>never()
                .timeout(Duration.ofSeconds(5))
        )
        .thenAwait(Duration.ofSeconds(5))
        .expectError(java.util.concurrent.TimeoutException.class)
        .verify();

The source never emits signals. When the virtual clock advances by five seconds, timeout cancels upstream and downstream receives TimeoutException. Adding doOnCancel to the source lets the test also verify that the upstream branch received cancellation.

## 10. Common Mistakes When Cancelling Subscriptions

**Waiting for onComplete after cancel.** Cancellation is not a completion signal. If you need to observe cancellation, use doOnCancel or doFinally with SignalType.CANCEL.

**Setting timeout at only one layer and assuming every stage is protected.** Publisher timeouts, connection timeouts, and HTTP read timeouts have different scopes. Place deadlines on the stages that genuinely need bounds.

**Self-subscribing in a controller or service and forgetting to manage the Disposable.** An independent subscription can continue after the HTTP request has finished. Create manual subscriptions only when the component owns and manages their lifecycle.

**Assuming cancel reverses side effects.** Cancelling a response does not delete committed transactions, recall already-sent messages, or undo completed external calls.

**Releasing resources only in the complete branch.** A stream can error or be cancelled. Use usingWhen or a cleanup mechanism covering all three branches.

**Assuming blocking tasks stop immediately on dispose.** Cancellation requires cooperation from sources and libraries. For custom code, provide stop check points and handle resources safely.

## 11. Subscription Lifecycle Design Checklist

Before putting a pipeline into an application, determine:

1. Who creates the subscription and which component owns the authority to cancel?
2. What condition triggers cancellation: timeout, client disconnect, user action, or shutdown?
3. Does cancellation stop only response emission, or must it also stop a background task?
4. Does the upstream source support cancellation and resource release?
5. How are resources closed in the complete, error, and cancel branches?
6. Do blocking tasks have cooperative stop points or appropriate cancellation APIs?
7. Which side effects are already committed and cannot be undone when the subscription is cancelled?
8. Are there tests confirming cancellation propagates to the source and timeouts are handled properly?

When subscription ownership, cancellation conditions, and cleanup policies are clearly defined, reactive pipelines avoid continuing work after no consumer remains. Timeouts, HTTP cancellation, and shutdown then become predictable and testable parts of the application lifecycle.
