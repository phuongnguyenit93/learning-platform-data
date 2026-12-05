# Rate Limiting (Backpressure)

*Throttling application event emission and processing so consumers are not overloaded*

In a Spring Modulith application, a module can emit events faster than listeners can process them. For example, the `orders` module receives a large burst of orders and emits `OrderPlaced`, while a `billing` listener must call a tax service and write invoice data. If events continuously arrive faster than listeners complete, task queues, memory, connection pools, or broker backlogs grow steadily. Eventually, latency climbs, timeouts appear, and other modules can be affected as well.

**Backpressure** is the practice of regulating data flow when the receiving side cannot keep pace with the emitting side. Instead of continuing to push work into an unbounded buffer, the system limits queued or in-flight work, slows down producers, pauses consumers, reduces intake rates, or rejects work in a controlled way once capacity is exhausted.

The goal is to keep the system inside a recoverable load region: memory and resources stay bounded, latency does not grow indefinitely, critical events are not silently dropped, and modules continue operating independently.

## 1. Recognizing When Consumers Cannot Keep Up

Suppose a producer emits an average of 500 events per second while the listener can process only 350 events per second. If that gap persists, the backlog grows by roughly 150 events per second. Adding threads may raise throughput up to a point, but if the listener is constrained by a database or external service, more threads only drive up contention and timeouts.

Common warning signs:

- Queued tasks in the executor or messages in the broker climb continuously.
- Age of the oldest unprocessed event grows even when producer traffic is steady.
- Consumer lag rises or queue depth fails to drain after peak hours.
- Thread pools saturate, tasks get rejected, or thread acquisition wait times rise.
- Database connection pools deplete, while lock contention and query latency climb.
- Timeout, retry, and duplicate rates grow with load.
- Heap grows because payloads or waiting tasks remain buffered in memory longer.

Backpressure should trigger on capacity and backlog signals, not solely on emitted event counts. A brief traffic spike can be absorbed by spare capacity; a small backlog that steadily ages can signal a more serious issue.

## 2. Distinguish Backpressure, Buffering, Throttling, and Load Shedding

These techniques are related but address different parts of the problem:

| Technique | How It Works | When It Fits |
|---|---|---|
| Buffering | Holds work in a queue or executor for later processing | Absorbs short bursts when clear capacity bounds exist |
| Backpressure | Signals or enforces limits so the source slows down to match receiver capacity | Producers and consumers coordinate or intake rate can be controlled |
| Throttling / rate limiting | Caps emissions or operations per unit of time | Protects listeners, brokers, or downstream APIs from exceeding quotas |
| Concurrency limiting | Caps how many tasks execute simultaneously | Controls threads, connections, and shared resources |
| Load shedding | Rejects or drops part of the load when capacity is exceeded | Protects critical services when work cannot all be deferred |

Buffering only delays overload if producers consistently outpace consumers. An unbounded queue can turn an overload spike into an out-of-memory failure later. Effective backpressure requires bounded buffers and explicit behavior when limits are reached.

## 3. Identifying Limit Points in the Event Flow

An event can cross multiple layers: business transaction, publication registry, listener executor, externalization adapter, broker, and consumer. Each layer has its own limits.

```mermaid
flowchart LR
    A[Producer module] --> B[Transaction and publication]
    B --> C[Listener executor]
    C --> D[Application listener]
    B --> E[Externalization adapter]
    E --> F[(Message broker)]
    F --> G[External consumer]
    D --> H[(Database / dependency)]
    G --> H
```

Locate which layer is building backlog or exhausting resources before picking a remedy. If the executor fills because listeners wait on the database, enlarging queue capacity only extends wait times. If the broker accepts messages fast while a consumer group falls behind, throttling the internal producer may not fix the actual bottleneck. If an external service enforces a quota, place rate limits close to calls to that service.

Set limits per listener group based on workload profile. A fast projection-updating listener should not be blocked by a slow email-sending listener. Separate executors or consumer groups can isolate flows with different priorities and resources.

## 4. Bounding Executors and Queues in Spring

For asynchronous listeners running via `TaskExecutor`, configure a bounded thread pool. `ThreadPoolTaskExecutor` lets you set thread counts, queue capacity, and the rejection policy when full.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;
import java.util.concurrent.ThreadPoolExecutor;

@Configuration
class EventListenerExecutionConfig {

    @Bean("applicationEventExecutor")
    Executor applicationEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("app-event-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.initialize();
        return executor;
    }
}
```

The numbers above are illustrative only. Choose pool sizes based on processing time, CPU count, connection pools, and dependent service limits. Queue capacity should reflect acceptable burst size and the maximum time events are allowed to wait.

The rejection policy is part of the design:

- `AbortPolicy` rejects tasks with an exception when the executor is full. The caller must handle the rejection and ensure the publication can recover via the configured mechanism.
- `CallerRunsPolicy` executes the task on the submitting thread, indirectly slowing the emitter. This creates backpressure, but can drag listeners onto transaction or request threads, altering latency and execution boundaries.
- Task-dropping policies such as `DiscardPolicy` or `DiscardOldestPolicy` can lose work unless backed by independent persistence and reconciliation; never use them for business events requiring reliable delivery.

With Spring Modulith, `@ApplicationModuleListener` is commonly used for post-commit asynchronous handling in a dedicated transaction. Verify which executor your Spring Modulith version and integration select, as well as what happens when tasks are rejected. Do not assume an arbitrary executor bean will be picked automatically without proper naming or wiring.

## 5. Backpressure at the Producer Boundary

If producers control request intake rate, they can apply limits before creating new work. For instance, an order creation API can check capacity or quota before accepting a new command. When thresholds are reached, return a retryable response such as `429 Too Many Requests` or `503 Service Unavailable`, with `Retry-After` where appropriate.

```java
if (!admissionController.tryAcquire()) {
    throw new ServiceUnavailableException("Event capacity is temporarily full");
}

try {
    orderService.place(command);
} finally {
    admissionController.release();
}
```

This is a simple admission control example; in production applications, capacity permits must be managed safely across multiple instances, distinguishing resources held during the request from asynchronous post-commit work.

Key point: once the business transaction has committed and the event has been emitted, you cannot return an error to the client as though the command were rejected merely because downstream listeners are overloaded. When load must be rejected, enforce admission control before commit or adopt an explicit asynchronous acceptance status such as `202 Accepted` with a tracking ID. Never let clients retry an already-committed command without an idempotency key.

## 6. Rate Limits and Concurrency Limits in Listeners

A rate limit caps operations per unit of time; a concurrency limit caps tasks running simultaneously. The two complement each other.

For example, an external pricing service allows only 100 requests per second. A listener can use a token bucket or rate limiter to pace calls. If no token is available, the handler should wait boundedly, schedule a retry, or leave the message unacknowledged depending on the transport. Do not hold database transactions and row locks while waiting long periods for tokens.

Concurrency limits help when each listener holds a connection or scarce resource. If the connection pool allocates only 20 connections to event work, setting concurrency much higher can starve synchronous requests of connections. Budget pools across the entire application.

When multiple instances run, in-memory rate limits govern only a single instance. When enforcing a global system limit or shared external service quota, use a distributed rate limiter or explicitly divide quotas across instances.

## 7. Backpressure with Brokers

When events are externalized to a broker, broker and consumer throttling mechanisms can be used:

- **RabbitMQ:** bound `prefetch` to control how many unacknowledged messages the broker delivers ahead to each consumer. Too high a prefetch buffers excessive messages in the consumer; too low can reduce throughput when processing is fast and network latency exists.
- **Kafka:** consumers can pause/resume partitions when downstream is overloaded while continuing to poll as required by the client to avoid unwanted rebalances. Commit offsets only after records are durably processed.
- **Retry queues:** route failed messages through backoff retry flows rather than continuously requeueing immediately.
- **Consumer concurrency:** scale consumer count in line with partitions, queues, and target system capacity.

With Kafka, adding consumers in a group increases parallelism only up to the assigned partition count. With RabbitMQ, adding consumers can raise concurrent load on databases or downstream APIs. Adding consumers does not automatically speed up the system if the bottleneck sits in downstream resources.

## 8. Bounding Buffers and Backlog Capacity

Every buffer requires clear bounds: item count, byte volume, maximum age, or a combination thereof. Bounding event count alone may not suffice when payload sizes vary widely. A queue of 10,000 tiny events differs sharply from 10,000 events with huge payloads.

When a buffer reaches its threshold, the system needs deterministic behavior:

- Slow down producers or pause accepting new work.
- Hold events in a durable store with managed capacity and retention.
- Reject new work before business transactions commit.
- Route non-urgent work to a separate queue or batch processor.
- Load-shed deferrable or droppable tasks per an approved business policy.

Never silently drop business events just to shrink queues. If a category of loss-tolerant telemetry or notifications must be dropped, explicitly define the data class, acceptable loss bounds, and metrics counting dropped items.

## 9. Coordinating Backpressure with the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications due to transactional listeners or externalization targets. The registry helps identify incomplete publications and recover delivery after failures. It does not automatically throttle producer rates, bound executor queues, or enforce end-to-end backpressure.

When the executor fills or listeners run slowly, understand clearly what publication state is recorded and what happens when task submission is rejected under your active configuration. Incomplete publications can be retried/resubmitted per application policy, but resubmitting too aggressively adds load onto already-overloaded consumers. Combine backoff, attempt caps, and capacity checks before resubmitting.

Do not run a tight resubmission loop to "flush the backlog." Recover the dependency first, confirm consumer capacity is healthy, and then ramp processing speed gradually. Watch publication age and completion rate to verify the backlog is genuinely shrinking rather than merely shifting from the registry to the executor or broker.

## 10. Protecting Shared Modules and Dependencies

One slow listener must not exhaust all threads or connections in the application. Isolate resources using:

- Separate executors for listener groups with distinct load profiles.
- Bulkheads or semaphores capping concurrent calls to dependencies.
- Dedicated connection pools or quotas for event tasks where architecture permits.
- Separate queues for critical work versus deferrable work.
- Per-dependency timeouts so threads are never held indefinitely.
- Business priority scheduling while preventing starvation of lower-priority groups.

Do not mechanically create a separate executor for every single listener. Too many tiny pools fragment resources and complicate operations. Split only when justified by SLOs, load, dependencies, or priority.

## 11. Batching, Coalescing, and Eliminating Redundant Work

Not every event requires its own read-model update. If a projection only needs the latest state, multiple changes for the same aggregate can be merged or applied in batches. For example, a sync flow may only need the latest version of `CustomerProfile`; intermediate updates can be coalesced if the business contract allows.

Batching reduces database and network overhead, at the cost of higher latency for the first event in a batch. Choose batch size and maximum wait time according to SLOs. Coalescing fits only events with replaceable semantics; never merge financial, audit, or state-transition events where each occurrence carries distinct meaning.

When processing batches, mark events complete only once durably applied. If part of a batch fails, track which events succeeded so retries target the right scope without repeating side effects.

## 12. Retries and Backoff Must Not Amplify Overload

When consumers are slow, aggressive retries inject extra load precisely when capacity is scarce. Use exponential backoff with jitter, cap retry attempts, and classify errors. Timeouts caused by an overloaded dependency should not trigger simultaneous immediate retries from every listener.

A policy can include:

1. A small number of fast retries for brief transient errors.
2. Increasing wait intervals via backoff plus jitter.
3. Limiting total attempts or maximum event age.
4. Moving persistently failing events to an investigation state or dead-letter queue per contract.
5. Resubmitting only once dependencies recover and consumers have capacity.

When reopening a large backlog, use a gradual ramp-up or small batches. Spiking concurrency abruptly can overload the database and external services all over again.

## 13. Metrics and Alerts for Backpressure

To tell whether the system is under pressure, monitor both flow rates and pending work:

- Event creation rate versus processing completion rate.
- Executor active threads, queue size, and task rejection counts.
- Incomplete publication count and age of the oldest publication.
- Broker queue depth, consumer lag, unacknowledged messages, and redeliveries.
- Listener processing duration p50/p95/p99.
- Database connection utilization, pool wait time, and timeouts.
- Retry rate, dead-letter count, and load-shed event count.

Alerts should combine backlog, event age, and recovery trends rather than firing on a single sample. A full queue for a few seconds can be a normal burst; a steadily growing queue paired with event age breaching SLO signals that consumers are falling behind. Distinguish a growing queue that is actively draining from a queue growing with no sign of draining.

Do not use `eventId`, `aggregateId`, or request IDs as metric tags due to high cardinality. Use bounded dimensions such as event type, listener, module, destination, and outcome; place specific IDs in logs or traces.

## 14. Testing Overload Behavior

Backpressure testing should apply load above processing capacity for a controlled window and verify the system enforces its bounds:

1. **Executor saturation:** slow down listeners until the queue hits capacity; confirm tasks are rejected or the source is throttled per policy.
2. **No silent loss:** confirm business events are not silently dropped when executors or buffers fill.
3. **Producer admission:** once capacity is exhausted, new commands are rejected pre-commit or return a tracked accepted status.
4. **Concurrency limit:** verify concurrent calls to dependencies never exceed quotas.
5. **Broker flow control:** test RabbitMQ prefetch or Kafka pause/resume under load.
6. **Retry storm:** prolonged dependency errors do not trigger unbounded retries.
7. **Recovery ramp-up:** once dependencies recover, backlogs drain smoothly without creating a second overload wave.
8. **Isolation:** a slow listener does not exhaust resources for critical listeners or requests.
9. **Metrics:** queue size, rejections, lag, processing rate, and event age accurately reflect system state.

Run load tests in environments close to production settings with clear boundaries. Never run overload tests against live production without an approved plan and scope.

## 15. Procedure When Backlogs Grow

When metrics show consumers falling behind, work in order:

1. Identify the listener, destination, or dependency creating the backlog; compare producer rate against completion rate.
2. Inspect thread pools, queue capacity, connection pools, broker lag, and processing times.
3. Classify the cause: brief burst, slow dependency, recurring error, under-provisioned concurrency, or oversized payloads.
4. Reduce incoming load or cap concurrency appropriately; avoid adding threads when dependencies are already saturated.
5. Remediate the dependency and verify consumers can process steadily.
6. Gradually increase concurrency or resubmission rate to drain the backlog.
7. Monitor event age, completion rate, retries, and resources until back to normal.
8. Reconcile failed or dead-lettered events; verify no business events were lost.

## 16. Key Takeaways

- Backpressure regulates rates when producers outpace consumers; unbounded buffering only postpones overload.
- Bound threads, queue capacity, concurrency, and rates at the exact bottleneck layer.
- `ThreadPoolTaskExecutor` needs bounded queues and suitable rejection policies; avoid policies that silently discard business events.
- Admission control must run before commands commit or use a tracked accepted status.
- RabbitMQ prefetch, Kafka pause/resume, and consumer concurrency are throttling tools at the broker layer.
- The Event Publication Registry tracks incomplete publications but does not provide backpressure by itself.
- Retries need backoff, jitter, caps, and controlled ramp-up when draining backlogs.
- Monitor producer rate, completion rate, queue size, event age, rejections, and dependent resources.

When every layer has explicit bounds, producers are throttled before accepting excessive work, and consumers run within resource capacity, the event flow can absorb bursts without letting backlogs grow unchecked. Combining backpressure with the publication registry, controlled retries, and metrics helps a Spring Modulith application sustain reliable event delivery under fluctuating load.
