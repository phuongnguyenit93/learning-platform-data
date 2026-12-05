# At-most-once: Delivering Events At Most Once in Spring Modulith

In an ordering application, the `ordering` module can publish events for `notification` to send confirmations, `analytics` to update statistics, or `audit` to record business trails. When designing an event delivery mechanism, the crucial question is not only **who publishes and who receives**, but also: *If a failure occurs, can the system miss an event, will it redeliver, and can the consumer process it multiple times?*

**At-most-once delivery** is a strategy in which, for **an identified event and a specific consumer**, the system is expected to deliver the event **no more than once** within a defined guarantee boundary. This means the consumer may receive it **once or zero times**. The advantage is avoiding redelivery mechanisms that cause duplicates at the delivery layer; the disadvantage is that **events can be lost when errors occur**.

This lesson belongs to the **Event Delivery Reliability** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. Within the scope of inter-module communication in Spring Modulith using application events, we will distinguish at-most-once from at-least-once, examine the limits of `ApplicationEventPublisher`, `@EventListener`, `@Async`, `@TransactionalEventListener`, the Event Publication Registry, and retries, and then practice choosing the right mechanism for business requirements and module boundaries.

> **Key takeaway:** At-most-once is an **agreement about delivery attempts**, not a promise that the event was delivered successfully, committed, finished processing by the consumer, or that side effects occurred only once.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Precisely define at-most-once in terms of **event ID**, **consumer**, and **delivery boundary**.
2. Distinguish between “published”, “dispatched”, “listener invoked”, “processed successfully”, and “side effects completed”.
3. Map out the failure windows that can lose events when using synchronous or asynchronous Spring events.
4. Understand why `@Async` does not mean durable at-most-once and why `@TransactionalEventListener(AFTER_COMMIT)` does not eliminate all event loss risks.
5. Compare at-most-once with at-least-once and effectively-once processing goals.
6. Explain the impact of acknowledgement/offset when forwarding integration events through a broker.
7. Identify scenarios where at-most-once is acceptable and business cases where this mechanism should not be used.
8. Design tests, logs, metrics, alerts, and an upgrade path to recovery-capable delivery when requirements increase.

## 2. Clearly Defining “At Most Once”

Consider an event with `eventId = E1` and a specific listener `analytics.OrderViewListener`.

| Delivery attempts of event E1 to listener | Allowed by at-most-once? | Remarks |
| --- | --- | --- |
| 0 | Yes | The event may be dropped before the listener receives it |
| 1 | Yes | The listener gets a chance to process; success or failure is a separate matter |
| 2 | No | The same event was redelivered to the same consumer |
| 3 or more | No | Violates the at-most-once goal at this boundary |

A conceptual formulation:

\[
\forall(e,c),\quad \text{deliveryAttempts}(e,c) \leq 1
\]

Where `e` is **an event identity** and `c` is **a consumer identity**. The formula is meaningful only when the system clearly defines how events and consumers are identified. If every retry generates a new `eventId`, counting only by the new event ID can hide the fact that **the same business action is published multiple times**.

### 2.1. The Guarantee Scope Must Be Stated

A statement like “the application uses at-most-once” lacks necessary detail. You need to specify:

- **Source:** an application `publishEvent(...)` call, an outbox record, or a message on a broker?
- **Target:** a listener bean, a consumer group, a process, or a business side effect?
- **Timeframe:** within a single JVM run, across restarts, or throughout message retention?
- **Retry mechanism:** is there automatic replay, HTTP caller retry, registry resubmission, or manual replay?
- **Identity:** is the event ID stable across attempts?

For example: “Within a single publish call and with no retry configured, an in-memory listener is scheduled at most once” is a **narrower**, testable statement. That statement **does not prove** that the entire flow from HTTP request to email will always process once or never duplicate.

### 2.2. At-Most-Once Delivery vs. At-Most-Once Processing

A listener can receive an event exactly **once** yet make two API calls due to a bug. Or an HTTP request may be retried after a timeout, causing the publisher to create **two different events** for the same business action.

Therefore, at least three concepts must be separated:

| Concept | What is counted | Example |
| --- | --- | --- |
| **Delivery** | Number of times the system transfers an event to a consumer | Broker delivers message E1 to listener |
| **Processing** | Number of times the consumer starts/executes event handling | Handler runs and writes state |
| **Business effect** | Number of actual business outcomes | Number of emails sent or loyalty points added |

At-most-once **delivery** does not automatically guarantee at-most-once **business effect**. Conversely, a system can deliver an event **multiple times** yet still produce only one business outcome thanks to idempotency.

## 3. Comparing At-Most-Once, At-Least-Once, and Exactly-Once

| Strategy | Expected delivery count | Key characteristic | Trade-off |
| --- | --- | --- | --- |
| **At-most-once** | 0 or 1 | Does not proactively redeliver the same event within the guarantee scope | Events may be lost |
| **At-least-once** | 1 or more, if durability/recovery conditions are met | Prioritizes not missing events that the system has durably accepted | Consumers may receive duplicates |
| **Exactly-once** | Exactly once within a defined and proven scope | Stronger goal for delivery/processing | Hard to guarantee across multiple systems and external side effects |
| **Effectively-once** | May deliver multiple times; side effects are deduplicated | Business outcome is equivalent to a single processing | Requires idempotency, transaction/unique constraint, or a suitable target API |

Do not treat these three names as “modes” that can be toggled with a single Spring Modulith annotation. Each mechanism has its own **point of success acceptance**, **failure scope**, and **consistency boundary**.

For example, when a consumer receives E1 twice but only creates a single record with a unique constraint on `eventId`, the delivery is **at-least-once/duplicate-tolerant**, while the business effect can achieve **effectively-once** in the consumer’s database. Do not call that delivery at-most-once.

## 4. Why Can At-Most-Once Lose Events?

A no-redelivery policy has a weakness: if work is already considered “delivered” before the consumer finishes processing, a failure can leave **no outcome** and **no subsequent retry**.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant T as Executor / transport
    participant C as Consumer
    P->>T: Deliver event E1
    T-->>P: Accepted / scheduled
    Note over T,C: Crash before consumer runs
    X--xC: No redelivery
    Note over P,C: E1 may be lost at the processing layer
~~~

In an asynchronous environment, “the task was accepted by the executor” differs from “the listener processed it successfully”. With a broker, “the message was sent/acked by the broker per configuration” differs from “the consumer committed the business change”.

Common failure windows:

1. **Before the event is published:** the publisher stops or hits an error branch; the event does not yet exist to be delivered.
2. **After publish but before the listener is scheduled:** dispatch/executor configuration fails or the task is rejected.
3. **After queuing in memory but before the worker runs:** the process crashes; an in-memory queue has no recovery capability.
4. **While the listener is processing:** the listener throws an exception or an external system times out; without retry, the work may remain incomplete.
5. **After the side effect but before recording completion:** it may be uncertain whether the side effect succeeded; if redelivery is attempted, duplicate outcomes must be handled.

**No retry** limits the number of attempts by the delivery layer, but it **does not resolve** whether a side effect occurred during ambiguous failure windows.

## 5. At-Most-Once in Internal Spring Application Events

Spring’s `ApplicationEventPublisher` allows publishing Java objects to listeners within the same Spring ApplicationContext:

~~~java
applicationEventPublisher.publishEvent(event);
~~~

With standard `@EventListener` and the default synchronous dispatcher, each eligible listener is typically invoked once **per publish call**. However, keep the limits in mind:

- Spring does not prevent a caller from **calling publish twice** for the same event.
- Two listener beans registered for the same event type are **two consumers**; both can receive it.
- If the publisher is retried by its caller, the event can be created and published again.
- An exception in a synchronous listener can affect the publish flow or source transaction; a caller retrying the whole business operation can create duplicate side effects.
- Events within the same JVM do not inherently have a durable record to recover after a crash.

Therefore, you should not claim that default `@EventListener` provides **end-to-end** at-most-once. What can be verified is how the dispatcher handles **a specific event publication** under the active configuration and scope.

### 5.1. Synchronous Listener and Processing Errors

~~~java
package com.example.shop.analytics.internal;

import com.example.shop.ordering.events.OrderDetailsViewed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderViewCounterListener {

    private final ViewCounter counter;

    OrderViewCounterListener(ViewCounter counter) {
        this.counter = counter;
    }

    @EventListener
    void on(OrderDetailsViewed event) {
        counter.increment(event.orderId());
    }
}
~~~

This is an example of a **statistical reaction that can tolerate missing a few views**. `ViewCounter` is an abstraction of the `analytics` module. A synchronous listener can increase the publisher’s response time, and an unhandled exception can propagate back to the publishing flow. If the task is purely observational, you may want to offload it from the main path using async; however, switching to async introduces additional task-loss windows.

## 6. Business Example: Order Details Viewed Event

We pick a scenario where **data loss is acceptable**: approximate counting of order detail page views. Once a user is authenticated and authorized to view an order, the `ordering` module publishes `OrderDetailsViewed`; `analytics` receives it to increment a counter. Losing a view does not corrupt order status, money, or customer entitlements.

### 6.1. Package Structure

~~~text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderViewReporter.java            # Default Public API
│   ├── events/
│   │   ├── package-info.java             # @NamedInterface("events")
│   │   └── OrderDetailsViewed.java       # Event contract
│   └── internal/
│       └── OrderViewEventPublisher.java
└── analytics/
    ├── package-info.java                 # allowedDependencies
    └── internal/
        ├── OrderViewCounterListener.java
        └── ViewCounter.java
~~~

The `ordering` module owns the fact “order details were viewed”; the `analytics` module owns the counter. The publisher **does not import** internal listeners or repositories of `analytics`.

### 6.2. Event Contract

~~~java
// com/example/shop/ordering/events/OrderDetailsViewed.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderDetailsViewed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderDetailsViewed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

`eventId` identifies **a single view event**, while `orderId` identifies **the order**. An order can have many legitimate views, so `orderId` cannot be used as a key to deduplicate all views.

If the event package is a subpackage, you can expose a named interface:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

### 6.3. Public API and Publisher

~~~java
// com/example/shop/ordering/OrderViewReporter.java
package com.example.shop.ordering;

import java.util.UUID;

public interface OrderViewReporter {
    void recordAuthorizedView(UUID orderId);
}
~~~

~~~java
// com/example/shop/ordering/internal/OrderViewEventPublisher.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderViewReporter;
import com.example.shop.ordering.events.OrderDetailsViewed;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderViewEventPublisher implements OrderViewReporter {

    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderViewEventPublisher(
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.events = events;
        this.clock = clock;
    }

    @Override
    public void recordAuthorizedView(UUID orderId) {
        events.publishEvent(new OrderDetailsViewed(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        ));
    }
}
~~~

The example assumes `recordAuthorizedView` is called **only after** the system has verified order access permissions and actually recorded the view. The method name does not replace authorization; in production, a service/caller must check permissions against the login session and `orderId`. A `Clock` bean needs to be configured in the application.

### 6.4. Consumer Dependency Boundaries

~~~java
// com/example/shop/analytics/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.analytics;
~~~

The `analytics` module is allowed to import `OrderDetailsViewed` without needing to import `ordering.internal`. This is an **architectural boundary**; at-most-once is a **delivery policy**. The two concepts complement each other rather than replace one another.

## 7. Using `@Async` with Best-Effort Listeners

When a statistical task should not block the request-processing thread, you can run the listener on an executor:

~~~java
package com.example.shop.analytics.internal;

import com.example.shop.ordering.events.OrderDetailsViewed;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class OrderViewCounterListener {

    private final ViewCounter counter;

    public OrderViewCounterListener(ViewCounter counter) {
        this.counter = counter;
    }

    @Async("telemetryExecutor")
    @EventListener
    public void on(OrderDetailsViewed event) {
        counter.increment(event.orderId());
    }
}
~~~

**Note:** this option replaces the synchronous listener in section 5. Do not register both beans incrementing the same metric in a real project unless you intentionally want to count two different metrics.

### 7.1. Executor Configuration

~~~java
package com.example.shop.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class TelemetryAsyncConfiguration {

    @Bean(name = "telemetryExecutor")
    Executor telemetryExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("telemetry-");
        executor.initialize();
        return executor;
    }
}
~~~

These parameters are illustrative only; real choices must be based on processing time, resources, load, and downstream service limits. If the executor accepts a task and the application crashes before it runs, data may be lost. If a task is rejected because the queue is full, scheduling errors may surface on the publishing thread depending on configuration.

### 7.2. Which At-Most-Once Strategy Is This?

In this **no-recovery/no-retry** example:

1. The publisher creates a new event for each valid view.
2. Spring forwards the event to registered listeners for that publish call.
3. The async listener is scheduled **once** by the standard dispatcher.
4. If the task is lost or fails, the application **does not proactively redeliver the same event**.

This is a **best-effort/no-retry model akin to at-most-once within a single dispatch scope**, not proof that the global system enforces an at-most-once protocol despite publisher retries, duplicate registrations, or runtime changes.

If a view is recorded twice from the HTTP client because the user reloads the page, those may be **two valid business events**. If the HTTP client automatically retries a request due to a timeout when the goal is to record only once for the same operation, you need a **request ID and business-layer deduplication**; the event delivery policy does not solve this automatically.

## 8. `@Async` Is Not a Durable Queue

An in-memory thread pool and queue offload work to worker threads, but they are not a durable event log.

| Failure timing | What can happen without recovery |
| --- | --- |
| Before the task is submitted | Event has not been received by the listener |
| Queue is full and task is rejected | Processing is not scheduled; publisher may get a submit error |
| Task is in the queue when the JVM is forcibly stopped | Task is lost |
| Worker is processing and the process crashes | Side effects may be incomplete |
| Async `void` method throws an exception | Publisher does not receive the exception synchronously; task fails unless handled separately |
| Application restarts | Old in-memory queue is not automatically restored |

Even when the executor is configured to wait for tasks on graceful shutdown, power loss, process kill, or node crashes can still lose work. If KPIs or business logic cannot tolerate losing events, **do not rely on plain `@Async` as a delivery guarantee mechanism**.

### Exceptions in Synchronous vs. Async Listeners

With a synchronous listener, exceptions can propagate back to `publishEvent(...)`. With an async listener returning `void`, exceptions occurring after submission are typically handled via async exception handling/logging. Neither automatically retries the event under a durable retry policy.

If you choose at-most-once for telemetry, define an explicit error policy: **failures may be ignored**, record metrics/logs safely, and avoid triggering retries that amplify load. If you do not want to impact requests, you must also handle executor task rejections in an agreed manner; do not silently swallow all publisher exceptions.

## 9. At-Most-Once and Transaction Boundaries

Spring event communication can be tied to the publisher’s business transaction. Two distinct questions arise:

1. **When is the listener allowed to start?** Before commit, after commit, or on rollback?
2. **If the listener does not finish, is it redelivered?** This is the delivery policy part.

### 9.1. Publishing Inside a Transaction

~~~java
@Transactional
public UUID placeOrder(PlaceOrderRequest request) {
    UUID orderId = repository.create(request);
    events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            orderId,
            clock.instant()
    ));
    return orderId;
}
~~~

`OrderPlaced`, `repository`, and `clock` here are parts of the ordering business example. `publishEvent(...)` is called **before the source transaction is confirmed committed**. A default `@EventListener` can run immediately at publish time; if it sends an email and the transaction later rolls back, the email is not automatically undone.

### 9.2. What Does an After-Commit Listener Solve?

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // React to a successfully committed transaction.
}
~~~

`AFTER_COMMIT` prevents reacting to rolled-back data. However, if the application commits to the database and stops before the callback finishes, **the reaction can still be missed without persistence/recovery**.

~~~mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Database
    participant E as Spring event infrastructure
    participant C as notification
    O->>DB: Write Order in transaction
    O->>E: publish OrderPlaced
    O->>DB: Commit
    DB-->>O: Commit succeeded
    Note over E,C: JVM stops before listener finishes
    Note over E,C: No recovery -> reaction may be lost
~~~

**Without a transaction:** `@TransactionalEventListener` does not fire by default when the publisher has no active transaction, unless `fallbackExecution` is enabled. This is phase-dependent behavior, not a system-wide at-most-once commitment.

### 9.3. `@ApplicationModuleListener` and the Registry

Spring Modulith’s `@ApplicationModuleListener` combines an **after-commit**, **asynchronous**, and **new-transaction** listener model. It is often a good fit for cross-application-module reactions, but the annotation itself does not claim every publication is processed exactly-once.

If the application configures the **Event Publication Registry** with persistence and a recovery/resubmission mechanism to re-run incomplete publications, a consumer may receive **the same event again** after a failure. At that point, the system prioritizes **not losing work** and no longer maintains a “never redeliver” strategy at that boundary.

Therefore, a problem requiring “at most once, loss allowed” and one requiring “must not lose, retries allowed” **should not be lumped into the same delivery policy**.

## 10. Why the Event Publication Registry Is Not an At-Most-Once Guarantee Tool

Spring Modulith’s Event Publication Registry tracks publications for supported listeners/infrastructure when proper persistence is configured. It helps identify completed or incomplete publications and can assist in reprocessing incomplete ones.

When a publication has been durably recorded but the listener fails:

- **Without recovery:** work may remain incomplete; an incomplete state can exist for operations to investigate.
- **If replay/resubmission is enabled:** the listener may be invoked again with the same event.
- **If the side effect occurred but completion was not recorded:** a replay can cause duplicate side effects if the consumer is not idempotent.

The registry does not remove the need for idempotency, nor does it guarantee recovery will work as expected unless storage, transaction managers, and recovery jobs are properly configured and tested.

### 10.1. Two Deliberate Choices

| Goal | Approach |
| --- | --- |
| **Non-critical telemetry, loss tolerable** | In-memory `@Async @EventListener`, no proactive replay; monitor errors/rejections appropriately |
| **Notifications or data updates requiring recovery** | After-commit listener with appropriate persistence/registry or outbox, controlled retries, idempotent consumer |

The choice depends on business requirements rather than wanting fewer or more annotations. Do not disable recovery for financial events, critical order states, or compliance operations just to keep an “at-most-once” label.

### 10.2. At-Most-Once Does Not Mean Idempotency

**Idempotency** is the ability to process a request multiple times without producing additional unintended outcomes. It is most useful when the system can retry and deliver duplicates.

In a system that is at-most-once **at the delivery layer only**, the consumer may still need idempotency because the source repeats the same business action, an API client retries, or a side effect is called multiple times due to a code bug. At-most-once delivery does not replace business invariants in the database.

## 11. Comparison with Message Brokers: Ack/Offset Dictate the Trade-Off

When internal events are externalized into integration messages, the delivery mechanism depends on the broker and consumer protocol. At-most-once is often modeled by deciding to **acknowledge receipt/processing before actually completing the work**.

### 11.1. Illustration with a Message Queue

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Consumer DB
    B->>C: Send message E1
    C-->>B: Early Ack / broker considers delivered
    Note over C,D: Process crashes before DB write
    Note over B,C: Broker does not redeliver E1 per chosen policy
    Note over D: Side effect is missing
~~~

With some message queues like RabbitMQ, automatic acknowledgement mode can cause the broker to consider a delivery completed without waiting for the application’s business callback to confirm success. **This introduces a risk of message loss**, not a recommendation for critical tasks.

Do not assume every ack mode across all brokers has identical semantics. Read the exact documentation for the broker/client version deployed and test disconnect, failover, and consumer crash scenarios.

### 11.2. Illustration with Kafka Offsets

To intentionally prioritize avoiding duplicate processing in a consumer workflow, one might **commit the read offset before executing the business task**:

~~~text
1. Poll record E1 at offset N
2. Successfully commit offset N+1 (next read position)
3. Process E1
4. If crash at step 3, next startup may not re-read E1
~~~

This is **ordering pseudocode**, not a complete Kafka client configuration. In cases where offset commit fails, rebalancing occurs, or multiple consumers exist, additional system conditions must be considered. In particular, **enabling auto-commit does not automatically mean at-most-once**: offsets can be committed at times detached from processing, and the consumer can still re-receive records after a failure.

For loss-averse processing, a common strategy is to process and persist data first, then commit the offset/ack; however, crashing between successful processing and acking can cause redelivery. That is why many systems choose **at-least-once + idempotency** instead of at-most-once.

### 11.3. A Durable Broker Can Still Yield Consumer At-Most-Once

Even when a broker durably stores messages, a consumer acking too early can still cause work to go unprocessed. **Broker durable storage** and **consumer acknowledgement policy** are two separate factors.

Similarly, ensuring a producer writes exactly one message to a topic is not enough to prove the side effect in the consumer’s database happens once.

## 12. Suitable and Unsuitable Use Cases for At-Most-Once

### When It Can Be Acceptable

- **Approximate telemetry:** page views, feature usage events for trend estimation, where losing a fraction of samples does not skew critical business decisions.
- **Self-healing best-effort signals:** e.g., non-critical UI suggestion updates that are periodically refreshed from a canonical state source.
- **Optional secondary notifications:** an event that does not affect entitlements or transaction decisions and where another channel exists for users to access the true state.

These cases must have **explicit acceptance of data loss**. Even for telemetry, losing events can introduce statistical bias; do not choose at-most-once if the data is used for billing, compliance reporting, or legal evaluation.

### When It Is Usually Unsuitable

| Business operation | Harm from losing an event | Direction to consider |
| --- | --- | --- |
| Recording successful payment capture | Ledger not updated, incorrect payment status | Durable publication, recovery, idempotency, and reconciliation |
| Sending mandatory shipping requests | Order paid but waybill never created | Suitable outbox/registry, retries, and workflow state |
| Crediting/debiting points or money | Incorrect entitlements or balances | Clear transactions, durable business logs, dedupe |
| Mandatory audit entries | Loss of compliance evidence | Durable audit logging per policy, reconciliation checks |
| Data sync between systems of record | Persistent state drift | At-least-once + idempotency, reconcile |

**How to decide:** ask “If this event is lost and nothing automatically redelivers it, what goes wrong?” If the answer involves finance, core data, legal obligations, or mandatory user experience, plain at-most-once usually falls short.

## 13. Does No-Retry Really Reduce Complexity?

At-most-once can reduce some transport-layer complexity because no event redelivery mechanism is needed. However, it **shifts the cost toward tolerating missing outcomes**.

| Aspect | When choosing best-effort no-retry/at-most-once |
| --- | --- |
| Publication storage | May not be needed for loss-tolerant telemetry |
| Consumer deduplication | May be simpler at the delivery boundary, but still needed if sources can repeat |
| Duplicate processing cost | Usually lower if truly delivered only once |
| Data loss cost | Can be high if chosen for the wrong business case |
| Investigability | Hard to tell if an event was lost unless recorded at checkpoints |
| Self-recovery | None unless another channel is designed |

Do not call at-most-once “simpler and faster” in every situation. If a team has to manually investigate missing business records, **total operational cost can exceed** designing recovery from the start.

## 14. Designing Proper Module Boundaries Even with At-Most-Once

The delivery policy does not dictate code ownership. In the view-count example, `ordering` publishes its contract in `ordering.events`, while `analytics` listens inside `analytics.internal`.

Spring Modulith can verify dependency direction:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void keepsModulesWithinPublishedApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

An error to avoid:

~~~java
// Do not import into analytics:
import com.example.shop.ordering.internal.OrderRepository;
~~~

Even if the repository is a `public` Java class, a consumer importing a type in an internal subpackage of the publishing module can violate Spring Modulith boundaries. Use an event contract, public API, or an intentionally exposed query API.

`verify()` **does not prove** that at-most-once is enforced at runtime. It verifies dependency architecture; delivery counts and failure behavior require dedicated tests.

## 15. Testing the Publisher: Which Events Were Published?

Spring Modulith supports `@ApplicationModuleTest` and `PublishedEvents` to verify events published from the module under test.

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderDetailsViewed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderViewPublishingTest {

    @Autowired OrderViewReporter reporter;

    @Test
    void publishesOneViewEventForOneInvocation(PublishedEvents published) {
        UUID orderId = UUID.randomUUID();

        reporter.recordAuthorizedView(orderId);

        assertThat(published.ofType(OrderDetailsViewed.class))
                .extracting(OrderDetailsViewed::orderId)
                .containsExactly(orderId);
    }
}
~~~

This test assumes `OrderViewReporter` operates in the test context, a `Clock` bean is configured, and authorization is checked prior to calling the example facade. It verifies that **one publisher call creates one event of the expected type**; it does not measure how many times listeners receive it or prove no-retry after a crash.

### Also Test Caller Re-Publication

If the service is called twice, the test above does not guarantee only one event is generated for the same action. Two events with different `eventId`s may be created. When an HTTP client retries, a request ID or idempotency key must be designed at the business layer if duplicate requests must be prevented.

This shows the **scope limit of guarantees**: testing a single publish does not equal verifying at-most-once across the entire client → publisher → consumer flow.

## 16. Testing Listeners and Event-Loss Scenarios

To evaluate an at-most-once policy, you also need to test *what does not happen*: no redelivery after consumer failure, if the application policy is truly no-retry.

### 16.1. Unit Testing Single-Event Handling

~~~java
package com.example.shop.analytics.internal;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.ordering.events.OrderDetailsViewed;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderViewCounterListenerTest {

    @Test
    void delegatesOneInvocationToCounter() {
        ViewCounter counter = mock(ViewCounter.class);
        OrderViewCounterListener listener =
                new OrderViewCounterListener(counter);
        OrderDetailsViewed event = new OrderDetailsViewed(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-25T08:00:00Z")
        );

        listener.on(event);

        verify(counter).increment(event.orderId());
    }
}
~~~

The test calls the listener method directly, so it proves **delegation logic when invoked once**. It **does not test `@Async`, Spring event dispatch, transactions, or system retry behavior**.

### 16.2. Integration Tests Need Controlled Conditions

Scenarios should be designed around the real configuration:

| Scenario | What to measure | Meaning |
| --- | --- | --- |
| Publish E1, executor operating normally | Handler receives E1 and produces one stat result | Happy path |
| Executor queue full, task rejected | Is the missed execution known? How does the caller react? | Verify rejection handling |
| Handler throws exception | Are there any automatic retries? Where is the error logged? | Verify actual no-retry |
| Process stops while task is still in queue | After restart, is E1 recovered? | Verify task-loss risk |
| Publisher called twice with same business intent | Does consumer receive two events or dedupe by request? | Distinguish source duplicate from delivery duplicate |
| Multiple listeners receive one event | Each consumer is identified independently | Do not confuse fan-out with duplicate delivery |

**Do not use fixed sleep durations as proof** of async execution or retry behavior. Use a barrier/latch with timeout, probes in Spring tests, or observable side-effect conditions. Crash tests require an integration environment capable of stopping a real process; ordinary unit tests do not prove durability.

### 16.3. Intentionally Re-Receiving the Same Event

If a test calls `publishEvent(event)` **twice with the same object and same `eventId`**, those two calls are **two publications**. When the listener receives it twice, that does not prove Spring retried automatically; the source actively published twice.

Pseudocode example:

~~~java
OrderDetailsViewed event = new OrderDetailsViewed(
        eventId, orderId, clock.instant()
);

publisher.publishEvent(event);
publisher.publishEvent(event); // Second publish by the caller.
~~~

If the application requires an event never to produce side effects twice even when the publisher repeats, dedicated deduplication or invariants are needed. No-retry at the delivery layer **does not handle** this scenario.

## 17. Observing At-Most-Once: Measuring What Can Be Lost

With a no-retry strategy, an event that fails to reach a consumer may **leave no pending publication** in a registry to investigate. Therefore, observability should match the value of the data.

| Measurement point | Suggested metric/log | How to read the result? |
| --- | --- | --- |
| Publisher | Count of events created/published by type | Indicates activity at the source, does not prove delivery |
| Dispatcher/executor | Tasks submitted, tasks rejected, queue depth | Detects overload before the consumer |
| Listener | Events started, succeeded, failed | Shows work actually received/completed |
| Business effect | Number of views recorded | Evaluates completeness of final data |
| Estimated loss rate | Compare counts across checkpoints | Hints at issues, though not exact delivery proof |

If each event fans out to multiple consumers, do **not** sum listener execution counts and compare to publish counts; compare by **event type and consumer identity**. One event can spawn one task for `analytics` and one task for `recommendation`.

### 17.1. Metric Limitations

If the entire process crashes before flushing logs/metrics, even the “published” count can be lost. Thus telemetry metrics only aid **estimation and alerting**; they do not turn at-most-once into a strictly reconciled delivery system.

For critical data requiring accurate reconciliation, maintain a durable source of state to compare against (such as business/outbox tables) rather than relying solely on in-memory counters.

### 17.2. Avoiding Information Leakage

Logs should prefer event type, consumer name, outcome, and safe correlation IDs. Do not log raw payloads containing personal information; `orderId` can still be sensitive when combined with other data, so adhere to log and access policies.

## 18. Decision Making: Choosing At-Most-Once Intentionally

Before finalizing the design, answer:

1. **Is losing an event acceptable?** State the concrete impact, not just “low importance”.
2. **If lost, who detects it?** Are there metrics, reconciliation, or another channel?
3. **Can state be reconstructed from a canonical source?** For example, can a dashboard be recomputed from committed transaction tables?
4. **Can the publisher or client retry?** If so, duplicates can arise at the source layer.
5. **Does the listener have irreversible side effects?** If so, idempotency is needed even if delivery is designed as no-retry.
6. **What is the event’s transaction requirement?** Does it need after-commit, or can it run immediately?
7. **Cost of loss vs. cost of duplication?** Which business failure is worse?
8. **When requirements change, is there an upgrade path to durable delivery?** Are there event IDs, stable contracts, and sufficiently independent consumers?

### Short Decision Matrix

~~~mermaid
flowchart TD
    A["Have a business event"] --> B{"Is event loss acceptable?"}
    B -->|No| C["Prefer durable publication and recovery"]
    C --> D["At-least-once + idempotency / appropriate workflow"]
    B -->|Yes| E{"Can it be handled best-effort?"}
    E -->|Yes| F["Consider bounded no-retry / at-most-once"]
    E -->|No| C
    F --> G["Test event loss, rejection, metrics, and source duplicates"]
~~~

This diagram shows design-level decision making; it does not imply Spring Modulith has a `deliveryGuarantee = AT_MOST_ONCE` switch.

## 19. Hands-On Exercise: Measuring a Best-Effort Listener

**Context:** `ordering` publishes `OrderDetailsViewed` after a user is authorized to view the order details page. `analytics` only needs approximate view counts; dropping some views during failures is approved by business requirements.

### Part A — Build the Event Path

1. Define the record `OrderDetailsViewed(eventId, orderId, occurredAt)`.
2. Expose package `ordering.events` using `@NamedInterface("events")`.
3. Write `OrderViewReporter` in the `ordering` module API; the publisher generates a new `eventId` per valid view.
4. Write the listener in `analytics.internal` with `@Async("telemetryExecutor") @EventListener`.
5. Do not configure replay for this telemetry flow; document the policy **loss-tolerant, no automatic retry**.

### Part B — Test Failure Cases

1. Verify one publisher call produces one event using `PublishedEvents`.
2. Verify the listener processes an event normally, incrementing the counter once.
3. Make the counter throw an exception; observe logs/exception handler and confirm the application **does not proactively redeliver** when retry is unconfigured.
4. Overload the executor so it rejects tasks; observe caller behavior and rejection metrics.
5. Issue two publish calls with the same event object; explain why this represents **two publishes from the source**, not automatic Spring retry.
6. Run the architecture test `ApplicationModules.verify()` to ensure the consumer only knows the public event contract.

### Part C — Compare with a Critical Flow

Suppose `OrderPaid` must trigger invoice issuance and ledger updates, and must never be lost:

1. Explain why applying the same no-retry policy as view counting is wrong.
2. Propose publication persistence/registry or an outbox aligned with the payment transaction.
3. Design an idempotent consumer using `eventId` and a data-writing transaction.
4. Map crash scenarios *before processing*, *after side effect but before completion*, and *during recovery*.
5. Explain why “enabling replay” allows delivery to repeat while business effects can still remain bounded via idempotency.

### Acceptance Criteria Table

| Criterion | Expected evidence |
| --- | --- |
| Contract exposed within proper boundaries | `ApplicationModules.verify()` PASS |
| One publisher call emits one event | `PublishedEvents` verifies payload/identity |
| Listener runs on the appropriate executor | Spring integration test / thread pool metrics |
| Failures are not auto-retried in telemetry flow | Exception/rejection tests per configuration |
| Most overload conditions are detectable | Queue depth, rejection, and listener error counters |
| Source duplicates are recognized | Test calling publisher twice, inspecting event IDs |
| At-most-once limits are explained | Identify at least two event-loss windows and guarantee scope |
| Financial flow has a recovery plan | Propose storage, retry/idempotency, and reconciliation |

## 20. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “At-most-once means the event is guaranteed to be processed once.” | It may be delivered **0 times** with no outcome |
| “Calling `publishEvent` gives end-to-end at-most-once.” | That is just the publish call; callers can repeat, listeners can fail |
| “`@Async` guarantees no events will be lost.” | In-memory queues can be lost on crashes or task rejections |
| “`AFTER_COMMIT` ensures an event is never lost.” | It ties the callback to commit; it does not provide durability/recovery |
| “Using a registry automatically gives at-most-once.” | Registry/recovery may redeliver incomplete publications |
| “If an event is received once, the side effect happens once.” | Consumer logic might repeat actions; the business source might emit two events |
| “Enabling Kafka auto-commit is at-most-once.” | You must check offset commit timing relative to processing; auto-commit alone does not establish that guarantee |
| “A durable broker guarantees the consumer processes the event.” | Early ack/offset commits can still lose the processing opportunity |
| “No retry means no need to monitor errors.” | On the contrary, drops can be silent; metrics matched to business value are needed |
| “Idempotency is pointless with at-most-once.” | It still protects against duplicates from callers, publishers, or business code |
| “At-most-once fits anything not needing real-time.” | Tolerating **latency** differs from tolerating **loss**; the two are not synonymous |

## 21. Self-Check Questions

**Question 1. Why does at-most-once allow a consumer not to receive an event?**

Because the goal is *not to deliver more than once*, rather than *must deliver at least once*. When a failure occurs without replay/recovery, an event can be missed.

**Question 2. A publisher calls `publishEvent(E1)` twice; Spring invokes the listener twice. Did Spring retry erroneously?**

No. Those are two calls from the publisher. Discussing duplicate delivery requires defining the boundary and distinguishing source behavior from transport/replay mechanisms.

**Question 3. Is `@Async @EventListener` a durable at-most-once queue?**

No. It schedules work on an executor; tasks can be lost on process crashes or rejected under overload, and it does not durably persist publications.

**Question 4. Does `@TransactionalEventListener(AFTER_COMMIT)` solve sending emails for rolled-back orders?**

It can prevent sending an email when the source transaction rolls back, provided the event is published within a valid transaction. However, it does not guarantee successful processing if the listener or application fails after commit.

**Question 5. Why should at-least-once + idempotency be preferred for critical financial events?**

Because losing an event can skew transaction data; durable storage and replay enable recovery, while idempotency bounds duplicate outcomes when the consumer receives the event again.

**Question 6. If a broker has persisted a message to disk, can the consumer still lose the chance to process it?**

Yes. If the message is acked or the offset is committed **before the work completes**, a consumer crash can stop the broker from redelivering even though the data was durably stored.

**Question 7. Without retry, a listener fails; how do you prove the system still meets requirements?**

You need business requirements accepting event loss, appropriate failure/rejection tests, monitoring of drop rates, and proof that missing data impact remains within acceptable thresholds. Do not rely merely on the absence of exceptions on the publisher side.

## 22. Conclusion

**At-most-once is a strategy that delivers an event to a consumer at most once within a defined boundary, accepting the possibility of zero deliveries.** In Spring Modulith, application events decouple publishing modules from receiving modules, but `@EventListener`, `@Async`, and `@TransactionalEventListener` do not automatically provide end-to-end delivery guarantees. Publishing, dispatching, processing, and completing business effects must be separated to avoid misjudging the system.

For best-effort tasks such as approximate telemetry, **no retry** can be a reasonable choice if event loss is acceptable and overload/failure detection is in place. For payments, shipping, invoicing, or critical audits, prefer a design with **durable publication, Event Publication Registry/outbox where appropriate, recovery, retries, and idempotent consumers**. Evaluating the trade-off between **event loss** and **duplicate processing** accurately is the foundation for building inter-module communication that is both loosely coupled and meets the reliability level the business truly requires.
