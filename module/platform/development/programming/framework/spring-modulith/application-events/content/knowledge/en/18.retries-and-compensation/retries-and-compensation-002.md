# Backoff when retrying application events

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate through business events, reducing direct dependencies and keeping module boundaries clear. When a post-commit event listener fails, the retry mechanism helps recover the work. **Backoff** determines the wait interval between retry attempts so the system has time to recover and avoids adding load onto an already failing service.

Backoff is one part of a retry strategy. It must go together with error classification, attempt limits, sufficiently durable state storage, duplicate-processing prevention, and observability. Simply repeating the listener continuously can turn a transient error into a cascading outage.

## 1. Where does backoff fit in the event lifecycle?

An event is published within a business flow. With a post-commit listener, the listener only runs after the event-publishing transaction has committed successfully. The Spring Modulith Event Publication Registry tracks the listener's publication; the publication is marked completed when the listener succeeds. If the listener fails, the incomplete publication can be detected and resubmitted.

The retry lifecycle with backoff typically proceeds as follows:

~~~mermaid
flowchart TD
    A[Transaction publishes event] --> B[Publication is recorded]
    B --> C[Listener processes after commit]
    C -->|Success| D[Publication completed]
    C -->|Transient error| E[Record failure count and retry time]
    E --> F[Wait until nextAttemptAt]
    F --> G[Resubmit publication]
    G --> C
    C -->|Permanent error or budget exhausted| H[Route to manual handling or compensation]
~~~

Three concepts should be distinguished:

- **Publication** is the delivery of one event to one listener. A single event can produce multiple publications if multiple listeners are interested.
- **Retry** is re-executing an incomplete publication after determining that the error is recoverable.
- **Backoff** is the policy for calculating when the next retry is permitted.

The Event Publication Registry provides a record of incomplete publications and the ability to recover them. The application must still decide which errors to retry, how long to wait, the maximum number of attempts, and when to switch to manual handling. When recovery across process restarts is needed, the registry must be configured with an appropriate durable store; in-memory state alone is insufficient to guarantee recovery across restarts.

## 2. Choosing a backoff strategy

There are several common strategies:

| Strategy | Calculation | When appropriate |
|---|---|---|
| Fixed delay | Wait the same duration every time | Low-load tasks, errors with predictable recovery time |
| Linear backoff | Wait duration grows evenly with failure count | Wanting gradual, predictable increases in wait time |
| Exponential backoff | Wait duration grows exponentially | Dependent service may be overloaded or have unknown outage duration |
| Exponential backoff with jitter | Exponential plus randomness | Multiple instances may retry at the same time |

With exponential backoff, let **n** be the number of recorded failures, starting at 1. The base wait duration is calculated as:

d(n) = min(d_max, d_0 × m^(n - 1))

Where:

- **d_0** is the initial wait duration.
- **m** is the multiplier, typically greater than 1.
- **d_max** is the maximum wait duration.

Example using an initial delay of 2 seconds, a multiplier of 2, and a 5-minute cap:

| Failure count | Base wait duration |
|---:|---:|
| 1 | 2 seconds |
| 2 | 4 seconds |
| 3 | 8 seconds |
| 4 | 16 seconds |
| 5 | 32 seconds |
| 6 | 64 seconds |
| 7 | 128 seconds |
| 8 | 256 seconds |
| 9 onward | 300 seconds |

An upper cap prevents wait times from growing indefinitely. However, plain exponential backoff can still cause multiple instances to retry at the exact same moments. That phenomenon is often called a *thundering herd*.

Jitter adds a random factor to the wait duration. For example, with 20% jitter, the system picks a value between 80% and 120% of the base delay, while still capping at **maxDelay**. This spreads retry attempts across instances over time.

Do not set wait durations too short just to lower latency. If the target service is overloaded, frequent retries increase resource contention, open connections, and queue depth. Choose wait intervals based on the service's characteristics, expected recovery time, and the business latency budget.

## 3. Classifying errors before applying backoff

Backoff does not turn every error into a recoverable one. Before scheduling a retry, the listener or orchestration layer must classify the cause:

| Error category | Examples | Handling approach |
|---|---|---|
| Transient | Network timeout, dropped connection, HTTP 503, database deadlock | Retry with backoff and attempt limit |
| Rate limited | HTTP 429 or throttling message | Respect **Retry-After** if provided; apply backoff and load limits |
| Configuration or access | Expired credentials, missing permissions, wrong endpoint | Retry only if an automated fix exists; otherwise alert and await intervention |
| Invalid data or business rule | Missing required field, disallowed business state | Do not retry indefinitely; route to business error handling or an appropriate compensation flow |
| Programming bug | Unexpected null, wrong mapping, violated invariant | Stop automatic retries or cap very tightly; log for bug fix |

Do not catch every **Exception** and treat it as transient. Doing so causes data errors or programming bugs to repeat over and over, wasting resources and obscuring the root cause. Define retryable error types, non-retryable error types, and a clear default policy for unclassified cases.

If an external service returns a specific wait duration, such as **Retry-After**, treat it as a constraint from the target service. Internal policy can pick the later of the service-requested time and the computed backoff time, while still enforcing agreed operational limits.

## 4. Integrating backoff with Spring Modulith

A listener in Spring Modulith can be declared with **@ApplicationModuleListener** to handle application events using the application's listener model. Example:

~~~java
@Component
class InvoiceProjectionListener {

    private final InvoiceProjection projection;

    InvoiceProjectionListener(InvoiceProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(InvoiceIssued event) {
        projection.apply(event);
    }
}
~~~

In this example, the listener updates a projection from the **InvoiceIssued** event. When the listener fails, the corresponding publication is not marked completed. The Event Publication Registry helps the application find incomplete publications and recover event delivery.

You can use **IncompleteEventPublications** to inspect and resubmit old incomplete publications. Example recovery operation using an age threshold:

~~~java
@Component
class PublicationRecovery {

    private final IncompleteEventPublications incompletePublications;

    PublicationRecovery(IncompleteEventPublications incompletePublications) {
        this.incompletePublications = incompletePublications;
    }

    void resubmitOldPublications() {
        incompletePublications.resubmitIncompletePublicationsOlderThan(
            Duration.ofMinutes(5)
        );
    }
}
~~~

This is an age-threshold resubmission operation. A fixed threshold does not automatically create an individual exponential backoff schedule for each publication. If per-failure backoff is needed, the application must store additional retry state—such as failure count and the next permitted attempt timestamp—and resubmit only due publications.

A retry coordination design can store the following fields:

| Field | Meaning |
|---|---|
| **publication_id** | Stable identifier of the publication to recover |
| **listener_id** | Listener receiving the publication |
| **failed_attempts** | Number of recorded failed processing attempts |
| **next_attempt_at** | Earliest timestamp when retry is permitted |
| **last_error_code** | Most recent classified error code |
| **last_error_message** | Truncated error message containing no secrets |
| **state** | State such as **PENDING**, **EXHAUSTED**, or **MANUAL_REVIEW** |
| **lease_until** | Processing lease expiration to prevent multiple instances retrying the same publication |

The workflow of a retry coordinator can be described as follows:

1. Read incomplete publications and due retry records.
2. Claim each record using a lease or equivalent lock mechanism so only one instance processes it at a time.
3. Re-verify that the publication is still incomplete and the prior error still falls into a retryable category.
4. If the retry budget is exhausted, transition the record to a state awaiting intervention and emit an alert.
5. If budget remains, compute the next retry timestamp, record the attempt, and resubmit the publication.
6. Let the Event Publication Registry confirm the processing result. Only consider a publication completed when the listener actually succeeds; a successful resubmit call does not mean the listener has finished processing.

When the listener runs asynchronously, the resubmit step may return before the listener finishes. Therefore, do not mark success simply because the resubmit call did not throw an exception. The registry remains the source of truth for publication state; the retry coordinator should reconcile this state on subsequent scans.

The coordinator can be run periodically using a scheduler:

~~~java
@Component
class PublicationRetryScheduler {

    private final PublicationRetryCoordinator coordinator;

    PublicationRetryScheduler(PublicationRetryCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Scheduled(fixedDelay = 15_000)
    void retryDuePublications() {
        coordinator.retryDuePublications();
    }
}
~~~

The scheduler only wakes the coordinator periodically. The coordinator itself must check **next_attempt_at**, claim records, limit the number of publications per batch, and verify registry state. Do not use **Thread.sleep()** inside a listener to wait for backoff: that holds a thread, reduces throughput capacity, and loses the retry schedule if the process stops.

## 5. Implementing an exponential backoff policy

A small policy class can compute wait durations independently from state storage and resubmission. The example below uses symmetric jitter around the base delay:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class ExponentialBackoff {

    private final long initialMillis;
    private final long maxMillis;
    private final double multiplier;
    private final double jitter;

    public ExponentialBackoff(
            Duration initialDelay,
            Duration maxDelay,
            double multiplier,
            double jitter) {

        this.initialMillis = initialDelay.toMillis();
        this.maxMillis = maxDelay.toMillis();
        this.multiplier = multiplier;
        this.jitter = jitter;

        if (initialMillis <= 0 || maxMillis < initialMillis) {
            throw new IllegalArgumentException("Invalid delay range");
        }
        if (!Double.isFinite(multiplier) || multiplier <= 1.0) {
            throw new IllegalArgumentException("Multiplier must be greater than 1");
        }
        if (jitter < 0.0 || jitter > 1.0) {
            throw new IllegalArgumentException("Jitter must be between 0 and 1");
        }
    }

    public Duration delayAfterFailure(int failedAttempts) {
        if (failedAttempts < 1) {
            throw new IllegalArgumentException("failedAttempts must be positive");
        }

        double exponential =
            initialMillis * Math.pow(multiplier, failedAttempts - 1);

        long baseMillis = exponential >= maxMillis
            ? maxMillis
            : (long) exponential;

        double factor = jitter == 0.0
            ? 1.0
            : ThreadLocalRandom.current().nextDouble(
                1.0 - jitter,
                1.0 + jitter
            );

        long jitteredMillis = Math.round(baseMillis * factor);
        long boundedMillis = Math.max(
            1L,
            Math.min(maxMillis, jitteredMillis)
        );

        return Duration.ofMillis(boundedMillis);
    }
}
~~~

Initialize the policy with 2 seconds initial, 5 minutes max, multiplier 2, and 20% jitter:

~~~java
ExponentialBackoff backoff = new ExponentialBackoff(
    Duration.ofSeconds(2),
    Duration.ofMinutes(5),
    2.0,
    0.2
);
~~~

After an attempt fails and is classified as transient, the coordinator increments the failure count and schedules the next attempt:

~~~java
int nextFailedAttempts = retryState.failedAttempts() + 1;

Duration delay = backoff.delayAfterFailure(nextFailedAttempts);
Instant nextAttemptAt = clock.instant().plus(delay);

retryStateStore.scheduleNextAttempt(
    retryState.publicationId(),
    nextFailedAttempts,
    nextAttemptAt
);
~~~

**retryStateStore** and **retryState** here are application-defined abstractions for storing retry state. They must use the same stable identifier as the tracked publication. Inject a **Clock** rather than calling system time directly in many places; this keeps timing logic consistent and easy to test.

When recording an attempt, consider what happens if the process stops between updating state and calling resubmit. One implementation approach is to claim the record, record the attempt along with the lease in a short transaction, and then perform the resubmit. If the process stops after recording but before resubmitting, the publication will be tried one cycle later; the registry still preserves the incomplete publication for recovery. The claim mechanism must expire so another instance can take over if a worker crashes.

## 6. Retry limits and handling budget exhaustion

Retries must not continue indefinitely. Define at a minimum:

- Maximum number of attempts.
- Maximum wait interval.
- Total duration a publication is allowed to remain in retry-pending state.
- Categories of errors eligible for automatic retry.
- Who or which workflow is responsible for handling publications whose retries have stopped.

When the budget is exhausted, transition the retry state to **EXHAUSTED** or **MANUAL_REVIEW**, emit an alert, and retain enough information for investigation. Do not delete incomplete publications just to clean up a dashboard. Operators need to know which event, which listener, what the last error was, and how many attempts were made. After the root cause is fixed, the publication can be proactively resubmitted via operational procedures.

Separate retry from compensation. Retry is appropriate when an operation did not complete due to a transient error and can be safely re-executed. Compensation is appropriate when a business step has already produced an effect that must be undone or offset by another business action. For example, if the system successfully reserved a slot but cannot complete payment after multiple attempts, releasing the reservation may be compensation. Do not automatically trigger compensation solely because of a single timeout: the operation on the target service may have succeeded even though the response was lost.

## 7. Ensuring safe repeated processing

An incomplete publication may be resubmitted after the listener has already performed part of the work. Therefore, retries in an event-driven system generally have to accept at-least-once delivery and design listeners to be idempotent.

Common techniques include:

- Events carry a stable **eventId**. The listener records the processed **eventId** with a unique constraint inside the same transaction as the business data update.
- When calling external services, pass an idempotency key if the service supports it.
- For projection updates, use safely repeatable update operations or check event versions to avoid applying stale data.
- Do not generate a new event ID for each retry. Resubmissions must represent the same business event.
- Keep listener transactions short and place data updates alongside the processed marker in one transaction when they belong to the same database.

For example, an inbox table can store pairs of event and consumer identifiers:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The listener begins by recording the event in the inbox. If the key already exists, the listener knows the event has already been processed and can exit safely. Writing to the inbox and changing business data must happen within the same transaction to avoid marking an event processed without updating business state, or vice versa.

Idempotency does not replace the Event Publication Registry. The registry tracks publications to listeners; an inbox or idempotency key protects business effects when the same event is delivered again. The two mechanisms solve different parts of the problem.

## 8. Observing and operating backoff

A retry policy is only useful when you can observe how it is behaving. Monitor the following metrics:

| Metric | What it reveals |
|---|---|
| Number of incomplete publications | Volume of unfinished work |
| Age of oldest incomplete publication | Stuck or unrecovered publications |
| Retry count by listener and error type | Listeners or dependencies failing frequently |
| Number of exhausted publications | Work requiring manual intervention |
| Time from failure to retry | Whether actual backoff matches configuration |
| Retry success rate | Whether retries are recovering work or merely repeating errors |

Logs should include event ID, publication ID, listener, current attempt, next retry time, error type, and correlation ID if present. Do not log tokens, credentials, personal data, or full sensitive payloads.

When running multiple instances, the coordinator must limit concurrency and use a claim/lease or equivalent lock to prevent multiple instances from resubmitting the same publication simultaneously. Also cap the number of publications processed per scan so retries do not starve resources from the new-event processing stream. If a dependency is throttling, concurrency limits can be applied at the dependency level rather than only per listener.

## 9. Testing retry policies

The policy and recovery flow can be tested at multiple layers:

1. **Formula test:** the first failure returns the initial delay; subsequent failures grow by the multiplier; results never exceed **maxDelay**.
2. **Jitter test:** results fall within the configured range and do not exceed the maximum limit.
3. **Error classification test:** transient errors are scheduled; permanent errors are not retried indefinitely.
4. **Timing test:** publications whose **next_attempt_at** has not arrived are not resubmitted; due publications are claimed strictly once under contention.
5. **Registry test:** a succeeding listener marks the publication complete; a failing listener leaves a recoverable publication behind.
6. **Restart test:** incomplete publications and retry schedules are recovered from durable storage after an application restart.
7. **Idempotency test:** resubmitting the same event creates no duplicate business effects.

To test timing, inject a fake **Clock** and advance time in tests instead of waiting in real time. For jitter, you can inject a random number source into the policy so tests produce deterministic results. Integration tests should assert both publication state and business data after both successful and failing runs.

## 10. Decisions to finalize before going to production

Before enabling automatic retries for a listener, be able to answer the following questions:

- Can the listener be re-run safely? Where is the event ID or idempotency key stored?
- Which exceptions are considered transient? Which exceptions must stop immediately?
- Which dependency characteristics determine the initial delay, multiplier, jitter, and maximum cap?
- What are the maximum retry count and maximum total retry duration?
- How are incomplete publications durably stored and queried?
- Does the coordinator prevent two instances from processing the same publication?
- When budget is exhausted, who receives the alert and what is the manual resubmission procedure?
- When an operation has already produced partial effects, should the business flow continue retrying or run compensation?

A well-configured backoff lets modules continue communicating through event contracts even when a listener or dependency suffers a short-term disruption. Combining a bounded retry schedule, a durable publication registry, idempotency, and monitoring turns recovery into a predictable, operable process while preserving business boundaries between Spring Modulith modules.
