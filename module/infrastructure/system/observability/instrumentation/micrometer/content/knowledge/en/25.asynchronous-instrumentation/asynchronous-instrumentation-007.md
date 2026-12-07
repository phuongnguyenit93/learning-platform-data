# Avoiding Double Counting on Re-Registration or Retries

In asynchronous processing, the same operation can produce multiple callbacks, listeners, or retry executions. If every callback increments a Counter or stops a Timer without coordination, a single business event can be recorded multiple times. The metrics then reflect how many times callbacks ran rather than how many operations actually occurred.

To avoid this bug, distinguish three actions: registering a meter with the registry, registering a callback to receive events, and recording a single completion. Micrometer can reuse a meter with the same identity, but that does not automatically prevent a listener from being registered twice or a callback from being processed repeatedly.

## 1. Three distinct kinds of registration and recording

The following operations serve different purposes:

| Action | Example | What to control |
| --- | --- | --- |
| Registering a meter | registry.counter("jobs.completed") | Meter identity: name and tags |
| Registering a callback/listener | eventBus.addListener(handler) | Number of active subscriptions |
| Recording an event | counter.increment() or sample.stop(timer) | Each logical event is recorded strictly per chosen semantics |

A meter can be registered once and then incremented thousands of times. Conversely, registering the same listener twice can make one event invoke the handler twice, even though both invocations write to the same Counter.

~~~mermaid
flowchart TD
    A["Initialize metrics"] --> B["Register Meter in Registry"]
    B --> C["Register listener / callback"]
    C --> D["Event is emitted"]
    D --> E{"Has this event been processed?"}
    E -- "No" --> F["Record Counter / Timer once"]
    E -- "Yes" --> G["Skip duplicate delivery"]
    F --> H["End"]
    G --> H
~~~

The key point is that idempotency must be applied at the right layer. Meter identity handles meter registration; subscription lifecycle handles callbacks; event identity or a completion guard handles recording.

## 2. Re-registering the same meter does not mean incrementing the Counter

Micrometer identifies a meter by Meter.Id, which includes its name and tags. When calling registry.counter() again with the same name and tags on the same registry, the registry normally returns the already-registered meter. Retrieving the reference again does not increment the Counter value.

~~~java
Counter first = registry.counter(
    "jobs.completed",
    "queue", "email"
);

Counter second = registry.counter(
    "jobs.completed",
    "queue", "email"
);

first.increment();
~~~

Both variables normally reference the same meter identity in that registry. After one increment, the value increases only once.

However, the following cases create different identities:

- Different meter name.
- Different tag keys.
- Different tag values.
- Different registry.

For example, queue=email and queue=report are two separate series. If a tag contains a request ID or job ID, each new value creates another series and causes cardinality to grow rapidly.

Do not rely on meter reuse to deduplicate events. If the same event calls increment() twice, the Counter still increases twice even though both calls use the exact same meter.

## 3. Registering a listener multiple times can duplicate events

A common bug is calling addListener() on every component restart, configuration refresh, or reconnect without closing the previous subscription.

~~~java
public void start() {
    eventBus.addListener(this::onJobCompleted);
}

private void onJobCompleted(JobCompleted event) {
    completedJobs.increment();
}
~~~

If start() is called three times, a single event can invoke the handler three times. The meter still has only one identity, yet the Counter increments three times.

Manage subscriptions like a lifecycle-bound resource. You need to know when a listener is created, when it is destroyed, and whether a new start is allowed to create a new subscription.

The example below uses a handle to prevent duplicate registration while the component is already active:

~~~java
import java.util.function.Consumer;

interface EventSource {
    AutoCloseable addListener(Consumer<JobCompleted> listener);
}

public final class JobMetricsListener implements AutoCloseable {

    private final EventSource eventSource;
    private final Counter completedJobs;
    private AutoCloseable subscription;

    public JobMetricsListener(
        EventSource eventSource,
        MeterRegistry registry
    ) {
        this.eventSource = eventSource;
        this.completedJobs = registry.counter("jobs.completed");
    }

    public synchronized void start() {
        if (subscription != null) {
            return;
        }
        subscription = eventSource.addListener(this::onJobCompleted);
    }

    private void onJobCompleted(JobCompleted event) {
        completedJobs.increment();
    }

    @Override
    public synchronized void close() throws Exception {
        if (subscription != null) {
            subscription.close();
            subscription = null;
        }
    }
}
~~~

start() creates a subscription only when no handle exists. close() cancels the current subscription and allows re-registering later. In a real application, you can use Spring lifecycle hooks such as PostConstruct, PreDestroy, SmartLifecycle, or the library's own subscription management mechanism.

Closing a listener does not necessarily cancel callbacks already queued before close. If the event source can redeliver events or old callbacks are still running, you still need event-level deduplication.

## 4. Distinguishing re-registration from event redelivery

Two situations are easy to confuse:

- **Duplicate subscription:** the same component registers multiple active listeners; one publish triggers multiple callbacks.
- **Duplicate delivery:** the event source delivers the same event again, such as message broker redelivery after a timeout or consumer restart.

Cancelling extra subscriptions solves the first case. It does not solve the second case because the broker can deliver the same message multiple times even when only one consumer listener exists.

If an event has a stable ID, you can use that ID to detect whether a logical event has already been processed:

~~~java
private void onJobCompleted(JobCompleted event) {
    if (!eventDeduplicator.markIfNew(event.eventId())) {
        return;
    }

    completedJobs.increment();
}
~~~

eventDeduplicator is an application-implemented abstraction. For critical business flows, marking processed events must be stored durably and coordinated with the business transaction. An in-memory HashSet only deduplicates within a process lifetime and can grow unbounded without eviction.

Metrics are not a transactional data store. If you need exact counts for payments, orders, or audits, use a database or event log as the source of truth; metrics are solely for operational observability.

## 5. Recording one completion using a completion guard

Callbacks can be invoked from competing paths: successful completion, timeout, cancellation, or error. If multiple paths can end an operation, you need a single winner to stop the Timer.

Use AtomicBoolean.compareAndSet(false, true) as a completion guard:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class TimedOperation {

    private final MeterRegistry registry;
    private final Timer.Sample sample;
    private final AtomicBoolean completed = new AtomicBoolean();

    public TimedOperation(MeterRegistry registry) {
        this.registry = registry;
        this.sample = Timer.start(registry);
    }

    public void finish(String outcome) {
        if (!completed.compareAndSet(false, true)) {
            return;
        }

        sample.stop(
            registry.timer(
                "business.operation.duration",
                "outcome", outcome
            )
        );
    }
}
~~~

Only the first callback flips the state from false to true and stops the sample. Subsequent callbacks do not record again. The outcome tag must belong to a finite set of values such as success, error, timeout, or cancelled.

The guard must belong to a specific logical operation. Do not use a single AtomicBoolean shared across all requests on a singleton service, or the first operation to finish will block all future recordings.

## 6. CompletableFuture: attaching multiple callbacks and recording once

CompletableFuture completes once, but an application can attach multiple dependent callbacks to the same future. If every callback stops the same Timer.Sample or increments the same Counter, one logical operation can be double-counted.

Example of a completion guard shared across branches:

~~~java
public CompletableFuture<Report> generate(ReportRequest request) {
    TimedOperation measurement = new TimedOperation(registry);

    CompletableFuture<Report> future = client.generateAsync(request);

    future.whenComplete((report, error) -> {
        measurement.finish(error == null ? "success" : "error");
    });

    // An independent timeout branch may also try to end the measurement.
    scheduler.schedule(
        () -> measurement.finish("timeout"),
        10,
        TimeUnit.SECONDS
    );

    return future;
}
~~~

If the future completes first, the callback records the result and the later timeout is ignored. If the timeout arrives first, timeout wins and the later completion callback does not record a second time. Decide clearly whether timeout only ends the measurement or must also cancel the actual work; those two actions are not automatically equivalent.

Each operation must have its own TimedOperation. When both the timeout callback and the future callback share the same measurement object, the guard protects that exact logical operation.

## 7. Retries: distinguishing attempts from logical operations

Retry means the same logical operation may execute multiple attempts. Attempt count and logical operation count are two distinct quantities.

For example, suppose a payment request succeeds on its third attempt:

- payment.attempts: records three calls to the provider.
- business.payment.duration: records once for the entire operation, including retries and backoff.

If you only have a single Counter named payment.completed and increment it inside every retry, the metric counts successful/failed attempts depending on placement, no longer reflecting the number of logical payments.

### Measuring each attempt

Create a new Timer.Sample for each dependency call:

~~~java
private PaymentResult authorizeAttempt(PaymentCommand command) {
    Timer.Sample attempt = Timer.start(registry);
    String outcome = "error";

    try {
        PaymentResult result = paymentGateway.authorize(command);
        outcome = "success";
        return result;
    } catch (RetryablePaymentException ex) {
        outcome = "retryable_error";
        throw ex;
    } finally {
        attempt.stop(
            registry.timer(
                "payment.attempt.duration",
                "outcome", outcome
            )
        );
    }
}
~~~

Each invocation of authorizeAttempt() creates a separate observation. Do not add attempt number, request ID, or payment ID as tags; those values are unnecessary for aggregate analysis and can create high cardinality.

### Measuring the entire logical operation

Start a Timer.Sample outside the retry loop and stop it once when a final result is reached:

~~~java
public PaymentResult authorize(PaymentCommand command) {
    Timer.Sample operation = Timer.start(registry);
    String outcome = "error";

    try {
        for (int attempt = 1; ; attempt++) {
            try {
                PaymentResult result = authorizeAttempt(command);
                outcome = "success";
                return result;
            } catch (RetryablePaymentException ex) {
                if (attempt >= MAX_ATTEMPTS) {
                    outcome = "exhausted";
                    throw ex;
                }
                backoff(attempt);
            }
        }
    } finally {
        operation.stop(
            registry.timer(
                "business.payment.duration",
                "outcome", outcome
            )
        );
    }
}
~~~

The overall Timer includes attempt durations and backoff. Each attempt has its own timer. Separating these two boundaries distinguishes a slow dependency from the total time users wait for the entire workflow.

The Counter for logical operations should be incremented at a single point per business definition: when accepted, when completed successfully, or when finished with any outcome. The attempt Counter is incremented inside each attempt. Use distinct names for the two concepts.

## 8. Reactive stream retries: watch out for resubscription

In Reactor, retryWhen can resubscribe to upstream. Operators placed before retry can re-run on each subscription. If you create a sample or increment a Counter at the wrong position, counts can be multiplied by the number of retries.

Example measuring each attempt:

~~~java
Mono<PaymentResult> attempt = Mono.defer(() -> {
    Timer.Sample sample = Timer.start(registry);

    return paymentClient.authorize(command)
        .doFinally(signal -> {
            String outcome = signal == SignalType.ON_COMPLETE
                ? "success"
                : signal == SignalType.CANCEL
                    ? "cancelled"
                    : "error";

            sample.stop(
                registry.timer(
                    "payment.attempt.duration",
                    "outcome", outcome
                )
            );
        });
});

return attempt.retryWhen(retrySpec);
~~~

Mono.defer creates a new sample whenever upstream is subscribed for each attempt. The attempt's doFinally records the duration of that attempt.

To measure the logical operation, create the sample outside the retried portion and place the stop point after retryWhen:

~~~java
return Mono.defer(() -> {
    Timer.Sample operation = Timer.start(registry);

    return createAttemptPublisher()
        .retryWhen(retrySpec)
        .doFinally(signal -> operation.stop(
            registry.timer(
                "business.payment.duration",
                "outcome", outcomeOf(signal)
            )
        ));
});
~~~

Here doFinally sits after retry, so it observes completion of the logical operation once retries finish or are cancelled. If the publisher can be subscribed multiple times independently, each subscription must have its own sample; place the entire sample creation inside Mono.defer at the logical operation boundary so a single sample is not shared across multiple subscriptions.

outcomeOf is an application function mapping the signal/result to a stable set of tags; if you need to distinguish business errors from technical errors, map from error type or final outcome rather than exception message.

## 9. Callbacks can arrive late after timeout or cancellation

A timeout does not necessarily stop background work. A success callback can arrive after the caller has already received a timeout. If both branches record to the Timer, one operation is counted twice or receives two conflicting outcomes.

Define the semantics explicitly:

- If timeout is the final outcome of the operation for the caller, timeout wins and late callbacks must not record again.
- If timeout is only the caller's wait budget while background work continues, separate request.wait.duration and background.execution.duration.
- If work is retried at the queue level, each execution can be an attempt; the logical job is counted once by job identity.

A completion guard picks one terminal outcome. It does not automatically cancel work, roll back side effects, or prevent an event from being reprocessed after a process restart.

## 10. MeterBinder re-registration and multiple registries

MeterBinder.bindTo(registry) may be called for different registries, such as when an application uses multiple backends. Registering the same meter identity in each registry is valid because each registry manages its own set of meters.

Within the same registry, repeated registration of the same identity usually reuses the existing meter. However:

- Do not increment Counters inside bindTo().
- Do not emit business events during binding.
- Do not create a new listener on every bind if the binder does not own the listener's lifecycle.
- Do not hold a global registry inside the binder and ignore the passed-in registry.
- Do not assume a binder is called only once during the entire application lifecycle.

A binder should only connect a state source to a registry. Updating state and recording events belong to the corresponding business flow or callback.

## 11. Exactly-once and the limits of metrics

In distributed asynchronous systems, delivery usually has at-least-once semantics. A consumer may process a message, commit business changes successfully, and then crash before acknowledging the message. The broker can redeliver the message after the consumer restarts.

An AtomicBoolean protects only callbacks within the same object/process. It does not survive restarts and does not participate in transactions with a database or broker.

If durable idempotency is needed:

1. Use a stable event ID or idempotency key.
2. Persist processed state using a unique constraint or inbox table.
3. Perform deduplication and business updates within the same transaction when possible.
4. Emit downstream events only after the transaction commits by design.
5. Record metrics after knowing the processing/deduplication result.

Even when business deduplication is guaranteed, metric updates are not atomic with database transactions. A process can stop between committing business changes and incrementing a Counter. Therefore, metrics are operational measurements subject to minor drift; financial reports or official counts must come from durable data stores.

## 12. Tags and cardinality when recording retries

Useful tags:

- outcome=success|error|timeout|cancelled|exhausted
- operation=authorize|capture|refund
- dependency=payment-provider-a if the set of dependencies is bounded
- retryable=true|false if this dimension is meaningful to query

Avoid:

- attempt=1,2,3,... if attempt counts have no strict bound or create too many series.
- event_id, job_id, payment_id, request_id.
- Exception messages, stack traces, or dynamic URLs.

If you need to know how many attempts an operation took, you can record a separate histogram/counter for attempt counts by bucket or use traces/logs to investigate individual operations. Do not turn per-operation identifiers into tags.

## 13. Testing against duplicate recording

Tests should simulate duplicate callbacks, a timeout racing with completion, and multiple retries. Example testing a completion guard:

~~~java
@Test
void recordsOnlyFirstTerminalCallback() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    TimedOperation operation = new TimedOperation(registry);

    operation.finish("success");
    operation.finish("timeout");
    operation.finish("error");

    Timer success = registry.find("business.operation.duration")
        .tag("outcome", "success")
        .timer();
    Timer timeout = registry.find("business.operation.duration")
        .tag("outcome", "timeout")
        .timer();

    assertThat(success).isNotNull();
    assertThat(success.count()).isEqualTo(1L);
    assertThat(timeout).isNull();

    registry.close();
}
~~~

For listeners, verify:

- Calling start() multiple times creates only one active subscription.
- Calling close() followed by start() creates exactly one new subscription.
- A single event increments the Counter only once.
- Redelivered events with the same event ID are deduplicated per policy.
- Different event IDs are still recorded independently.

For retries, verify:

- Each attempt is recorded exactly once.
- The logical operation is recorded once after its terminal result.
- Backoff is included in the overall timer but not in the attempt timer.
- Exhausted, timeout, and cancellation have clear outcomes.
- Reactive resubscription creates a new sample for each attempt.
- A publisher subscribed twice creates two independent logical operation samples.

## 14. Common pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling increment() inside bindTo() | Rebinding can increment the Counter extra times | Only register meters in the binder |
| Calling addListener() on every start without keeping a handle | One event triggers multiple callbacks | Manage subscription lifecycle |
| Thinking the same Meter.Id deduplicates events | Duplicate callbacks still increment the Counter multiple times | Deduplicate events or completions |
| Incrementing the logical counter inside a retry | One operation is counted multiple times | Separate attempt metrics and operation metrics |
| Sharing one Timer.Sample across attempts | Durations merge or stop multiple times | Create a separate sample per attempt |
| Placing reactive sample outside subscriptions | Multiple subscriptions share one sample | Create the sample inside defer |
| Ignoring late callbacks | Timeout and success are both recorded | Use a terminal guard or separate semantics |
| Using only AtomicBoolean for message redelivery across restarts | Duplicates still occur after process restart | Use a durable idempotency key |
| Using event ID as a tag | Cardinality grows without bound | Use event ID for deduplication, not as a metric tag |

## 15. Steps to design idempotent instrumentation

When instrumenting an asynchronous flow:

1. Identify a logical operation and the attempts belonging to it.
2. Choose separate meters for logical operations, attempts, and corresponding durations.
3. Register meters stably with low-cardinality names and tags.
4. Manage listeners/subscriptions with explicit handles and lifecycles.
5. Use an event ID to deduplicate deliveries if the source can redeliver.
6. Use a completion guard to record only one terminal result per operation in-process.
7. Create a new Timer.Sample for each attempt; keep a separate sample for the whole operation.
8. With Reactor, place attempt samples inside defer and measure the logical operation after retry.
9. Test duplicate callbacks, timeout races, cancellation, retry exhaustion, and restarts/redelivery.
10. Use a database or event log as the accurate source for business counts that require guarantees.

Micrometer manages meter identity, while the application is responsible for deciding how many times an event or operation is recorded. When re-registering, manage subscriptions and avoid side effects during binding. When retrying, measure attempts and logical operations separately. With competing callbacks, use a completion guard; for message redelivery across restarts, use durable idempotency at the business layer. This ensures metrics reflect the exact semantics dashboards and alerts expect.
