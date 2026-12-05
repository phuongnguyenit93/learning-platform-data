# Event Retries and Their Impact on Metrics

## 1. The Problem: A Single Event Can Be Processed Multiple Times

In a Spring Boot application structured with **Spring Modulith**, application modules communicate through events to reduce direct coupling. The `orders` module publishes `OrderPaid` after recording payment; the `notifications` module receives the event and calls a notification provider. If the provider returns HTTP 503 or the connection drops, the listener must handle the error so business notifications are not lost and the system can observe what happened.

This is a practical topic under **Asynchronous Events** in the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. Beyond describing application module boundaries and the module graph, this module uses **Actuator, event metrics, tracing, and context propagation** to verify interactions across modules at runtime. With asynchronous events, failing to distinguish a business event from individual listener invocations can easily make metric charts misleading.

Objectives for this lesson:

- Distinguish **in-invocation retries** from **republishing an incomplete publication** after a failure or restart.
- Understand the role of transactional event listeners, the **Event Publication Registry**, and why listeners must surface errors properly.
- Design bounded retries with backoff, error classification, and **idempotency** for safe duplicate handling.
- Define metrics that separate **events**, **invocations**, **attempts**, **retries**, **success/failure**, and **backlog**.
- Use Micrometer, Spring Boot Actuator, Prometheus, and tracing to diagnose rising retry rates; verify with unit/integration tests simulating failures.

### 1.1. Event Flow Diagram

```mermaid
flowchart TD
    A["Module orders<br/>Record payment in transaction"] --> B["publishEvent(OrderPaid)"]
    B --> R["Event Publication Registry<br/>(when durable store is present)"]
    B --> C["Transactional event listener<br/>after commit"]
    C --> D["Async executor"]
    D --> E["Module notifications<br/>@ApplicationModuleListener"]
    E --> F{"Call provider"}
    F -->|Success| G["Listener completed<br/>publication completed"]
    F -->|Transient error| H["Retry + backoff<br/>bounded attempts"]
    H --> F
    F -->|Attempts exhausted| I["Throw error from listener"]
    I --> J["Incomplete publication<br/>needs recovery mechanism"]
    J -.->|Controlled republish| C
```

The diagram depicts **two levels of recovery**. The loop from `H` back to `F` represents attempts within *one* listener invocation. The path from `J` back to `C` represents a *new listener invocation* when an incomplete publication is republished. These two levels increment counters in different ways.

## 2. Concepts to Distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| **Domain event** | A business event with a stable identifier | `OrderPaid(eventId=E-42)` |
| **Publication** | Work to deliver an event to a specific listener; one event can yield multiple publications | `E-42 → NotificationListener` |
| **Invocation** | One listener execution starting; a publication can produce multiple invocations when republished | Listener runs at 10:00 and again at 10:05 |
| **Attempt** | One actual execution of the fallible operation inside an invocation | API call 1, 2, 3 |
| **Retry** | An additional attempt after a prior failed attempt; as counted here, retry = 2nd attempt onward | 3 attempts = 2 retries |
| **Completed publication** | Listener finished successfully and the system recorded completion | API call succeeded, listener returned normally |
| **Outstanding/incomplete publication** | Publication recorded but not yet completed successfully | Listener threw an exception after three attempts |
| **Duplicate delivery** | Same event delivered multiple times, or side effect occurred without completion being recorded | Timeout after recipient already sent the notification |

**One event does not equal one API call.** For example, an `OrderPaid` event runs in a listener for the first time with 3 failed attempts; after a restart, the system republishes the publication and the listener succeeds on the first attempt. In total there are **1 domain event, 1 publication, 2 invocations, 4 attempts, 2 internal retries, 1 failed invocation, and 1 successful invocation**. You cannot treat attempt counts as the number of paid orders.

One event can trigger multiple listeners. For instance, if `OrderPaid` is handled by both `notifications` and `loyalty`, it can create two distinct publication tasks. Therefore, backlog and processing outcomes generally must be measured per **publication + listener**, whereas the domain event is the business unit.

## 3. How Does Spring Modulith Handle Listener Errors?

### 3.1. Publishing Events Inside a Transaction

A typical flow:

```java
package com.example.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record OrderPaid(UUID eventId, String orderId) {}

@Service
class OrderPaymentService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderPaymentService(ApplicationEventPublisher events,
                        OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void markPaid(String orderId) {
        orders.markPaid(orderId); // Update business data
        events.publishEvent(new OrderPaid(UUID.randomUUID(), orderId));
    }
}
```

`OrderRepository` here is the application's data-access port. The example assumes it exists and `markPaid` updates the record within the current transaction. The event carries a stable `eventId` so clients and consumers can identify redeliveries. Never generate a fresh `eventId` on each retry.

If the listener is configured to run **after transaction commit**, it will not execute its business side effect when the payment-recording transaction rolls back. Publishing an event *inside* a transaction does not mean an HTTP call from the listener also participates in that same transaction; transaction boundaries, executors, and durability must be evaluated separately.

### 3.2. `@ApplicationModuleListener` and the Publication Registry

Spring Modulith provides the convenience annotation `@ApplicationModuleListener` for asynchronous event listeners. Typically, it combines transactional event listening, asynchronous execution, and a dedicated transaction for listener processing. It is well suited for decoupling the publishing module from the consuming module.

```java
package com.example.notifications;

import com.example.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentNotificationListener {

    private final NotificationDelivery delivery;

    PaymentNotificationListener(NotificationDelivery delivery) {
        this.delivery = delivery;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        delivery.send(event); // Must throw on incomplete processing
    }
}
```

When integrating the **Event Publication Registry** with an appropriate store (JPA/JDBC or another technology supported by your Spring Modulith version), a publication targeting a transactional listener can be persisted durably and marked completed only after the listener succeeds.

Distinguish three states:

1. **Publish/commit succeeded:** the business transaction commits, and the system records supported publications.
2. **Listener succeeded:** the listener method finishes normally; the registry can mark the publication completed.
3. **Listener failed:** an exception escapes the listener; the publication can remain incomplete for recovery.

The word **"can"** matters: actual durability depends on the event publication repository dependency, transaction configuration, listener type, and framework version. `@Async` alone or an in-memory event publisher **does not turn event dispatch into durable messaging**. Inspect the application's real configuration and event publication storage tables.

**Do not equate having a registry with infinite automatic retries.** Detecting and republishing incomplete publications may be triggered via configuration, APIs, schedules, or operational mechanisms of the version in use. Verify your system's actual recovery behavior with integration tests; never assume infinite retries or automatic replay in every Spring Modulith version.

### 3.3. A Dangerous Bug: Swallowing Exceptions

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    try {
        gateway.send(event);
    } catch (Exception ex) {
        log.error("Notify failed: {}", event.eventId(), ex);
        // DANGEROUS: returns normally even though sending failed
    }
}
```

When a listener only logs and returns, the publication management layer has no way to know the side effect failed; the publication may be marked **completed**. A "handler success" counter may increment while the notification was lost. Logging does not replace a failure signal.

Fix this by catching only errors you can recover from completely; if unresolved after retries, **let the exception escape**:

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    delivery.send(event); // Throws exception once retries are exhausted
}
```

Also be careful with Spring Retry's `@Recover`: if a recover method only logs and returns normally, the listener externally appears complete. You may use recover to enqueue into a dead-letter/error queue **only if that is a clearly defined, durable business outcome**; if the goal is to keep the publication incomplete for republishing, recover must signal failure accordingly.

## 4. Designing Retries: Limits, Backoff, and Error Classification

A retry policy cannot simply be "retry on any exception." It must answer:

- **Which errors are transient?** Timeouts, HTTP 429, HTTP 503, brief connection drops; retrying may help.
- **Which errors are permanent?** Invalid payload schema, permanent lack of permissions, invalid business data, business-level rejection; retrying usually only adds load.
- **How many times and for how long?** For example, 3 attempts with 200 ms and 400 ms backoff, plus a per-HTTP-request timeout.
- **Is it idempotent?** The provider may have processed the request while the client only saw a timeout.
- **What happens when attempts are exhausted?** An exception escapes the listener; check incomplete publications and follow a clear recovery procedure.

**Exponential backoff** reduces call rate when a partner service is overloaded. **Jitter** (randomized delay) prevents multiple instances from retrying simultaneously. If outages last minutes or hours, do not block worker threads sleeping through long backoffs; use a scheduled replay/queue mechanism and enforce rate limits.

### 4.1. Configuring Spring Retry

A straightforward approach is using `RetryTemplate` at the outbound caller layer. An isolated bean separates retry policy from event logic and makes counting each attempt straightforward.

Spring Boot example using `org.springframework.retry:spring-retry` (letting project dependency management choose the version):

```java
package com.example.notifications;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.support.RetryTemplate;

@Configuration
class DeliveryRetryConfig {

    @Bean
    RetryTemplate notificationRetryTemplate() {
        return RetryTemplate.builder()
                .maxAttempts(3)                      // Including the first attempt
                .exponentialBackoff(200, 2.0, 2_000) // Milliseconds
                .retryOn(TransientDeliveryException.class)
                .build();
    }
}
```

This snippet targets **Spring Retry versions supporting `RetryTemplate.builder()`**. With a different version, check the builder API or use equivalent `RetryPolicy`/`BackOffPolicy` beans. `maxAttempts(3)` means at most **3 total calls**, not "initial try + 3 retries."

If your version's builder lacks jitter, configure a dedicated backoff policy; the goal is to avoid thundering herds when many events fail together. Some retry patterns execute within the same listener transaction; avoid letting failed DB writes in an earlier attempt taint the transaction for the next attempt. When retries involve critical DB mutations, consider independent transactions per attempt or invocation-level retries.

### 4.2. Listener Calling a Metered Service

Full example measuring `attempt`, `retry`, `invocation`, and `duration`:

```java
package com.example.notifications;

import com.example.orders.OrderPaid;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

interface DownstreamNotifier {
    // Partner accepts eventId as idempotency key.
    void notifyPaid(String eventId, String orderId);
}

class TransientDeliveryException extends RuntimeException {
    TransientDeliveryException(String message) {
        super(message);
    }
}

@Service
public class NotificationDelivery {

    private static final String HANDLER = "payment-notification";

    private final DownstreamNotifier client;
    private final RetryTemplate retry;
    private final MeterRegistry meters;

    public NotificationDelivery(DownstreamNotifier client,
                                RetryTemplate notificationRetryTemplate,
                                MeterRegistry meters) {
        this.client = client;
        this.retry = notificationRetryTemplate;
        this.meters = meters;
    }

    public void send(OrderPaid event) {
        Timer.Sample sample = Timer.start(meters);

        try {
            retry.execute(context -> {
                int attemptNumber = context.getRetryCount() + 1;

                meters.counter(
                        "demo.event.delivery.attempts",
                        "handler", HANDLER).increment();

                if (attemptNumber > 1) {
                    meters.counter(
                            "demo.event.delivery.retries",
                            "handler", HANDLER).increment();
                }

                // Timeout after partner receipt can still happen.
                // Therefore the client must send the same eventId on every attempt.
                client.notifyPaid(
                        event.eventId().toString(),
                        event.orderId());

                return null;
            });

            meters.counter(
                    "demo.event.delivery.invocations",
                    "handler", HANDLER,
                    "result", "success").increment();

        } catch (RuntimeException ex) {
            meters.counter(
                    "demo.event.delivery.invocations",
                    "handler", HANDLER,
                    "result", "error").increment();

            // Required so the registry knows the invocation failed.
            throw ex;

        } finally {
            sample.stop(meters.timer(
                    "demo.event.delivery.invocation.duration",
                    "handler", HANDLER));
        }
    }
}
```

Here `Timer` measures **total duration of a single invocation**, including backoffs and downstream calls, while the `attempts` counter increments for **every actual call** to `notifyPaid`. The `retries` counter increments starting from the second attempt. The `invocations` counter increments exactly **once** when the invocation finishes, tagged with `result` `success` or `error`.

**Error classification belongs in the `DownstreamNotifier` adapter**, for example mapping timeouts and HTTP 503 to `TransientDeliveryException`, while HTTP 400 from an invalid payload maps to a non-retryable exception. This example intentionally leaves out the HTTP adapter because error mapping depends on protocol and partner semantics. If an adapter returns a `boolean` or a "failed" response without throwing, `RetryTemplate` will treat that attempt as successful; establish a strict error-signaling contract.

In real code, make sure the `notificationRetryTemplate` bean is injected unambiguously when multiple `RetryTemplate` beans exist, using `@Qualifier` if needed. Only attach bounded-value tags such as `handler` and `result` to metrics; never put `eventId`, `orderId`, stack traces, or parameterized URLs into metric tags.

### 4.3. Caution When Placing Retries Inside an Async Listener

`@ApplicationModuleListener` already manages the lifecycle of a listener invocation. When `RetryTemplate` lives **inside** the business method called by the listener, all attempts belong to one invocation:

- If attempt 2 succeeds, the method returns and the publication is considered completed.
- If all 3 attempts fail, an exception exits the listener and the publication may remain incomplete.
- If an incomplete publication is republished, the listener starts **a new invocation**; `RetryTemplate` attempt counts start from 1 again.
- Arbitrarily raising `maxAttempts` can overload the partner and saturate the async thread pool.

Do not stack multiple retry layers without budgeting. If the HTTP client retries 3 times, `RetryTemplate` retries 3 times, and registry replay runs again: one event can trigger **9 network requests in a single invocation**, plus more on replay. The retry metrics in the example count `RetryTemplate` attempts and do not see hidden retries inside the HTTP client; choose one layer to own retries or instrument inner layers as well when truly required.

## 5. Idempotency: The Prerequisite for Safe Retries

Retries raise completion likelihood, but can also execute side effects **multiple times**. Suppose a partner receives a notification and sends an email, yet the HTTP response is lost: the client sees a timeout, retries, and sends the email twice. Even with durable publications, redelivery can still occur if marking completion fails after the side effect already happened.

Therefore, design for **at-least-once delivery** and require consumers/partners to enforce **idempotent side effects** whenever duplicates are disallowed:

- Use a fixed `eventId` generated by the publisher, or a stable business key such as `paymentId`, across every attempt and replay.
- If the partner supports an idempotency key, pass that key in the request—never regenerate it on retries.
- In internal consumers, record processed status by `(handler, eventId)` with a unique constraint when the side effect and marker can share **the same transaction**.
- For side effects in external systems, writing to a local DB cannot form an atomic transaction with HTTP. Combine receiver-side idempotency or reconciliation if effective exactly-once semantics are required.
- Track **duplicates suppressed** separately, e.g., `demo.event.delivery.duplicates`; do not count a skipped duplicate as a new business delivery.

Sample deduplication table for PostgreSQL:

```sql
CREATE TABLE processed_event (
    handler_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);
```

Do **not** insert a "processed" row first and then call the external system without recovery: if the process crashes between the two actions, replay will see the deduplication row and skip a side effect that never occurred. For external APIs, partner-enforced idempotency keys or an outbox/dispatch state machine with reconciliation is much safer.

## 6. How Do Event Retries Change Metrics?

### 6.1. Concrete Numerical Walkthrough

Suppose we observe `PaymentNotificationListener` configured for up to 3 attempts. Numbers are **illustrative**, not built-in Spring Modulith metrics:

| Sequence of Events | Domain events | Invocations | Attempts | Retries | Invocation success | Invocation error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Event A succeeds immediately | 1 | 1 | 1 | 0 | 1 | 0 |
| Event B fails once, succeeds on attempt 2 | 1 | 1 | 2 | 1 | 1 | 0 |
| Event C fails all 3 attempts, publication left incomplete | 1 | 1 | 3 | 2 | 0 | 1 |
| Event C is republished and succeeds immediately | 0 new events | 1 | 1 | 0 | 1 | 0 |
| **Total** | **3** | **4** | **7** | **3** | **3** | **1** |

Reading the table accurately:

- There are **3 business events**, yet **7 partner attempts**. Treating 7 as the number of paid orders inflates business activity on dashboards.
- There are **4 invocations** because C ran again; the invocation error ratio is **1/4**, which does not mean "25% of domain events were lost." After replay, A, B, and C all completed.
- **3 retries** are recorded for in-invocation retries; if "retry" is defined to include replays too, add **a separate metric for redelivery** and document the counting rule clearly.
- While C had not yet been replayed, this listener's publication backlog rose by 1; after successful replay, backlog dropped by 1. Monotonic counters do not decrement, so backlog must be measured from current state (gauge/query).

### 6.2. Designing the Metric Set

| Proposed Metric | Type | When Incremented / How Measured | Interpretation |
| --- | --- | --- | --- |
| `demo.event.delivery.attempts` | Counter | Each attempt calling the partner | Send volume; can exceed event count |
| `demo.event.delivery.retries` | Counter | 2nd attempt onward within the same invocation | Internal retry frequency |
| `demo.event.delivery.invocations{result=success/error}` | Counter | When a listener invocation ends | Outcome of each listener run |
| `demo.event.delivery.invocation.duration` | Timer | Whole invocation duration, including backoff | Listener latency seen by caller |
| `demo.event.delivery.duplicates` | Counter | Consumer detects already-processed event and skips | Signal of redelivery or duplicate input |
| `demo.event.publications.outstanding` | Gauge | Incomplete publications from the registry store | Current backlog needing recovery |
| `demo.event.publications.oldest.age` | Gauge | Age of the oldest incomplete publication | Severity of backlog |
| `demo.event.delivery.recoveries` | Counter | A publication is republished successfully; instrument replay hook | Recovery effectiveness after failure |

The `publications.*` and `recoveries` metrics in the table are **custom recommendations**, not a claim that Spring Modulith emits all of those exact names out of the box. To measure backlog/age, pull accurate data via the event publication registry API provided by your version or via a lightweight store adapter that avoids expensive queries. Avoid querying internal framework tables directly as a stable contract if a supported API exists.

Example definition of "retry ratio" per attempt in a time window:

\[
\text{Retry ratio} =
\frac{\text{attempts with index} > 1}
     {\text{total attempts}}
\]

In the table above, the retry ratio over total attempts is `3/7 ≈ 42.9%`. This measures additional load caused by retries, **not** event loss rate or event success rate.

Another metric is **invocation error ratio**:

\[
\text{Invocation error ratio} =
\frac{\text{invocations ending with an exception}}
     {\text{all finished invocations}}
\]

In the table: `1/4 = 25%`. Systems with replay also need metrics for **outstanding publications**, **backlog age**, and **unique business side effects** to know whether the system eventually converged.

### 6.3. Why Is "Success Rate" Easy to Misread?

Common counting mistakes:

1. Counting successful attempts as successful events: multiple attempts of the same event get mixed up.
2. Counting every per-attempt exception as "event failed": the event may succeed on the next retry.
3. Incrementing a success counter when an HTTP request returns 200 while the partner processes asynchronously and later rejects: name success counters after **what was actually confirmed**.
4. Using `process uptime` or single-instance counts as global totals: restarts and scaling distort direct comparisons unless proper rates and aggregations are used.
5. Watching only counters: counters never drop after backlog clears, so they cannot replace state gauges.

Therefore, qualify "success" at each layer: *network request succeeded*, *listener invocation succeeded*, *publication marked completed*, or *business side effect confirmed by partner*. Never lump these concepts into an ambiguous `events_success_total` metric.

## 7. Observing with Spring Boot Actuator, Micrometer, and Prometheus

Commonly needed dependencies (Gradle Kotlin DSL example; use BOMs/compatible Spring Boot–Spring Modulith versions for your project):

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    // Choose the event publication repository suited to your project,
    // e.g., a starter supporting JPA in your version.
    implementation("org.springframework.modulith:spring-modulith-starter-jpa")

    implementation("org.springframework.modulith:spring-modulith-observability")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.retry:spring-retry")
    implementation("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Depending on version, starter/storage artifact names or registry activation may differ; consult docs and the BOM for your pinned version. Adding dependencies does not replace verifying publisher transactions, publication tables, and scheduler/republication policies. If the app uses JDBC rather than JPA, choose the matching repository instead of pulling in JPA just for the example.

In test environments or protected internal networks, expose Actuator endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: order-service
```

Use `GET /actuator/metrics` to discover meter names, then query `demo.event.delivery.attempts` to inspect measurements and tags. With the Prometheus registry, scrape data at `/actuator/prometheus` when exposed. **Never leave observability endpoints unprotected on the public Internet**; access controls must match your deployment environment.

Micrometer converts dot-separated names to Prometheus naming conventions. For example, counters in code are commonly exported as `demo_event_delivery_attempts_total` and `demo_event_delivery_retries_total`; the Timer `demo.event.delivery.invocation.duration` exports series such as `..._seconds_count` and `..._seconds_sum`. Verify exact names directly at `/actuator/prometheus`, as conventions and registry versions can vary.

Illustrative PromQL queries:

```promql
# Attempts per second per handler
sum by (handler) (
  rate(demo_event_delivery_attempts_total[5m])
)

# Ratio of retry attempts to total attempts over 5 minutes
sum(rate(demo_event_delivery_retries_total[5m]))
/
clamp_min(sum(rate(demo_event_delivery_attempts_total[5m])), 0.001)

# Failed invocations per second per handler
sum by (handler) (
  rate(demo_event_delivery_invocations_total{result="error"}[5m])
)

# Average duration per invocation over a 5-minute window
sum(rate(demo_event_delivery_invocation_duration_seconds_sum[5m]))
/
clamp_min(
  sum(rate(demo_event_delivery_invocation_duration_seconds_count[5m])),
  0.001
)
```

These templates are only meaningful once meters are registered and sufficient samples exist in the window. Timer p95 histograms require configuring histogram/SLO bucket publishing beforehand; by default only `count` and `sum` may exist. Break dashboards down by `handler`, `result`, and application module while tracking backlog via an actual gauge.

### 7.1. Tag Cardinality and Operational Cost

Prometheus creates a time series per unique label combination. `handler=payment-notification`, `result=success/error`, and `module=notifications` form a bounded, controllable set. Attaching `eventId`, `customerId`, `orderId`, or exception messages as labels creates series growth proportional to transaction volume, driving up memory usage and query latency.

Specific identifiers remain valuable, but belong in **structured logs** and **trace/span attributes** according to data and security policies, for example:

```text
timestamp=... level=WARN module=notifications
eventId=7d0d... handler=payment-notification
attempt=2 result=retryable_error
exceptionType=TransientDeliveryException traceId=...
```

Metric labels should use normalized categories such as `exception.category=timeout/overloaded/invalid/unknown`, never dynamic exception strings. When the same event replays multiple times, logs correlated by `eventId` distinguish each invocation even across application restarts.

## 8. Tracing and Context Propagation During Retries

Async execution processes an event on a **different thread** from the publisher. Without context propagation, `traceId`/`spanId` or MDC correlation can vanish when the listener runs. When a request triggers multiple events, missing context makes it hard to follow paths across the module graph and diagnose why notification retries spiked.

Illustrative configuration for Spring Framework versions supporting `ContextPropagatingTaskDecorator`:

```java
package com.example.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncEventExecutorConfig implements AsyncConfigurer {

    @Override
    public Executor getAsyncExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("modulith-events-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Here `AsyncConfigurer` supplies the decorated executor to `@Async`, while `ContextPropagatingTaskDecorator` transfers Micrometer-managed observation/tracing contexts. You need matching context-propagation/observation dependencies and a tracing bridge; to export traces externally, also configure an exporter (e.g., OTLP) and sampling. **Verify actual traces** before assuming all context propagates.

Boundaries of propagation:

- **Within the same process**, propagation can carry context from task enqueue time onto the executor thread.
- **After a restart or replay of a stored publication**, original thread-local context no longer exists; you cannot rely on a task decorator to restore a parent trace from an old process.
- **Across external systems**, use the appropriate trace-propagation standard (such as W3C Trace Context) if the receiver supports it; business correlation requires a durable `eventId`/`correlationId` in the payload or persisted metadata.
- Do not rely on `ThreadLocal` implicitly surviving thread hops without proper capture/restore; pooled threads also risk leaking stale MDC values from prior tasks if context is not properly cleaned up.

To analyze retries with traces, a helpful span hierarchy is `orders.markPaid` → `notifications.onOrderPaid` → `notifications.notifyPartner`. Attach small-cardinality attributes like `module.name`, `event.type`, `retry.attempt`, and `outcome`; `eventId`, if permitted by policy, aids per-transaction lookups in traces/logs without becoming a **metric tag**. Spring Modulith observability instruments module interactions depending on version and config; do not assume every custom retry attempt automatically gets its own span. Wrap client calls in an Observation/span or instrument the HTTP client when per-attempt visibility is needed.

Module documentation/graphs tell you **which modules are allowed to interact**, whereas metrics/traces tell you **how they actually interacted at runtime, and where latency or failures occurred**. When retries jump in `notifications`, cross-reference the module graph with trace call chains to pinpoint the failing dependency rather than staring only at local listener logs.

## 9. Testing Retries and Metric Behavior

### 9.1. Unit Test Verifying Exact Call Counts

Test `NotificationDelivery` in isolation: use `SimpleMeterRegistry`, a gateway stub failing twice before succeeding, and minimal retry delay so the test runs deterministically.

```java
package com.example.notifications;

import com.example.orders.OrderPaid;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class NotificationDeliveryTest {

    private RetryTemplate fastRetry() {
        return RetryTemplate.builder()
                .maxAttempts(3)
                .fixedBackoff(1) // Only 1 ms in test
                .retryOn(TransientDeliveryException.class)
                .build();
    }

    @Test
    void retriesTwiceThenSucceedsAndReportsMetrics() {
        var calls = new AtomicInteger();
        DownstreamNotifier gateway = (eventId, orderId) -> {
            if (calls.incrementAndGet() < 3) {
                throw new TransientDeliveryException("Temporary HTTP 503");
            }
        };

        var meters = new SimpleMeterRegistry();
        var delivery = new NotificationDelivery(gateway, fastRetry(), meters);
        var event = new OrderPaid(UUID.randomUUID(), "ORD-42");

        delivery.send(event);

        assertEquals(3, calls.get());
        assertEquals(3.0,
                meters.get("demo.event.delivery.attempts")
                      .tag("handler", "payment-notification")
                      .counter().count());
        assertEquals(2.0,
                meters.get("demo.event.delivery.retries")
                      .tag("handler", "payment-notification")
                      .counter().count());
        assertEquals(1.0,
                meters.get("demo.event.delivery.invocations")
                      .tags("handler", "payment-notification", "result", "success")
                      .counter().count());
        meters.close();
    }

    @Test
    void exhaustedRetriesLeaveFailureVisibleToCaller() {
        var calls = new AtomicInteger();
        DownstreamNotifier gateway = (eventId, orderId) -> {
            calls.incrementAndGet();
            throw new TransientDeliveryException("Service unavailable");
        };

        var meters = new SimpleMeterRegistry();
        var delivery = new NotificationDelivery(gateway, fastRetry(), meters);

        assertThrows(TransientDeliveryException.class,
                () -> delivery.send(
                        new OrderPaid(UUID.randomUUID(), "ORD-42")));

        assertEquals(3, calls.get());
        assertEquals(1.0,
                meters.get("demo.event.delivery.invocations")
                      .tags("handler", "payment-notification", "result", "error")
                      .counter().count());
        meters.close();
    }
}
```

These assertions verify a clear contract: three calls, two retries, one successful invocation in the first case; three calls, one failed invocation in the second. This test does **not** prove the registry persists incomplete publications or replays them after a restart.

### 9.2. Integration Test for Post-Failure Publication Recovery

To prove real durability, build an integration test with a **real event publication repository** (test database with matching JPA/JDBC) and **real transactions**:

1. Register a listener that initially throws `TransientDeliveryException` for an event with a fixed `eventId`; publish the event inside a transaction and commit.
2. Verify the listener was called and the publication remains **incomplete** in the registry. Do not use arbitrary `Thread.sleep` calls to guess async completion; use bounded waiting with condition assertions.
3. Trigger the recovery/publication resubmission mechanism **supported by your project's Spring Modulith version**, or perform an actual restart if that is the operational path. Do not fake it by calling the listener method directly and calling it a replay.
4. Let the next attempt succeed; verify the publication transitions to completed, is no longer outstanding, and **the business side effect occurs only once** thanks to idempotency.
5. Check metrics: invocations may be 2, attempts depend on retry policy; final backlog is 0, even though an error invocation counter incremented earlier.

Also test the scenario where a partner API call succeeds but the response is lost. If the partner honors idempotency keys, two requests with the same `eventId` must yield one side effect; if not supported, a clear reconciliation policy is required.

### 9.3. Observability Tests

Your metrics/tracing test suite should verify:

- **No retries** on permanent errors, **retries** on whitelisted transient errors.
- No dynamic ID labels on counters; time-series count stays bounded across thousands of events.
- Exceptions escape the listener once retries exhaust; no catch-and-return path exists.
- The executor propagates observation context across async tasks (when tracing and decorator are enabled).
- During post-restart replay, `eventId` stays intact even though the original `traceId` is gone.
- Dashboards recognize a rising retry ratio without misinterpreting it as rising new-event volume.
- The backlog gauge reflects registry state, even when recovery is disabled.

## 10. Operations: From Indicators to Action

A practical diagnostic reference:

| Signal | Common Hypothesis | What to Check |
| --- | --- | --- |
| `attempts` up, `retries` up, `invocations/error` low | Transient errors recovered by retries | Partner latency, HTTP 429/503, backoff cost and load |
| `retries` up, `invocations/error` up, backlog up | Internal retries insufficient, publications left incomplete | Partner outage, timeouts, replay policy, backlog age |
| `success` up, `duplicates` up | Redelivery active and duplicate side effects intercepted | Event ID, deduplication constraints, post-restart reprocessing |
| `invocation.duration` p95 up, `attempts` flat | Operation slow on first attempt | Thread pool, downstream latency, DB contention |
| `invocations` down, backlog up | Consumer not picking up or finishing work | Async executor, queue saturation, transactions, scheduler |
| Traces broken between publisher and listener | Missing context propagation or replay from old process | `TaskDecorator`, observation bridge, durable correlation ID |

### 10.1. Alerts Worth Watching

Do not start with identical hardcoded thresholds across all services. Pick thresholds based on SLOs and real traffic, and include alerts for:

- **Outstanding publications > 0 for too long**, especially when oldest publication age exceeds processing targets.
- **Retry rate rising above baseline** over a window with sufficient sample size.
- **Invocation error ratio rising simultaneously with backlog**.
- **P95/P99 invocation duration exceeding latency budgets**, especially when backoffs or downstream timeouts stretch execution.
- **Anomalous duplicate side-effect counts** (if measurable in the business system), not just duplicate attempts.

An absolute backlog threshold of 0 causes false alarms in systems with continuous work in flight. Prefer alerting on **age of the oldest incomplete publication**, sustained backlog duration, and completion rate per handler.

### 10.2. Incident Investigation Checklist

1. Identify the `handler` or module experiencing rising error and retry rates.
2. Open a trace for a failed event; compare time spent in the listener, retry backoffs, and HTTP client.
3. Classify the exception as transient vs. permanent; review retry policy and timeouts.
4. Inspect publications in the registry, incomplete records, and the current version's republishing mechanism.
5. Verify the idempotency key stays constant across retries/replays; if duplicate delivery was possible, check actual side effects.
6. Trigger controlled manual replay only after understanding business consequences and idempotency; then verify backlog drops.
7. Tune retry budgets, executor sizing, rate limits, or partner handling based on root cause; confirm metrics return to baseline.

In multi-module systems, use the module graph/architecture docs to see which consumers and downstream dependencies are affected; use Actuator metrics to measure blast radius and tracing to follow individual execution chains.

## 11. Comprehensive Hands-On Exercise

**Scenario:** Module `orders` publishes 100 `OrderPaid` events; module `notifications` allows up to 3 attempts. 80 events succeed on the first attempt; 15 succeed on attempt 2; 5 fail all 3 attempts. Once the partner recovers, all 5 incomplete events are republished and succeed on their first attempt.

Calculate the metrics per this lesson's definitions:

| Phase | New Events | Invocations | Attempts | Internal Retries | Invocation Success | Invocation Error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial processing | 100 | 100 | `80×1 + 15×2 + 5×3 = 125` | `15×1 + 5×2 = 25` | 95 | 5 |
| Republish 5 incomplete events | 0 | 5 | 5 | 0 | 5 | 0 |
| **Total** | **100** | **105** | **130** | **25** | **100** | **5** |

Once all succeed, this listener's backlog returns to **0**. Across the whole scenario, the retry ratio is `25/130 ≈ 19.23%`; the invocation error ratio is `5/105 ≈ 4.76%`. Do not interpret the `5` invocation errors as `5` permanently lost events: those very 5 publications were replayed successfully. The "100 success" figure here is **invocation successes**, which only happens to equal the unique domain event count because no duplicate successful replay occurred; in other scenarios they can differ.

Implement it yourself:

1. Define `OrderPaid(eventId, orderId)`, publish inside `orders`'s transaction, and build an `@ApplicationModuleListener` in `notifications`.
2. Configure `RetryTemplate` capped at 3 attempts with backoff, distinguishing HTTP 503 from invalid payload errors.
3. Instrument `attempts`, `retries`, `invocations{result}`, and `invocation.duration` with `MeterRegistry`.
4. Add a stable idempotency key on a mock partner; prove a timeout after partner processing does not run the side effect twice.
5. Wire up a durable publication registry and test restarting/republishing incomplete events; measure backlog before and after.
6. Open Actuator/Prometheus in a test environment, inspect actual meter names, and write a retry-rate query.
7. Enable tracing and executor context propagation; correlate pre- and post-restart traces using `eventId` in logs.
8. Map the `orders` → `notifications` boundary in the module graph; explain how counters and traces validate the module interaction.

### Self-Check Questions

1. Why can a single event generate 3 attempts yet only 1 invocation?
2. Why can logging an exception and returning from a listener cause the system to **lose the chance to recover** a publication?
3. How do `RetryTemplate` retries differ from the registry republishing an incomplete publication?
4. When an HTTP request times out after the receiver already completed it, what stops a retry from causing a duplicate side effect?
5. Why should `eventId` be omitted from Prometheus labels yet still logged?
6. In what scenario is the retry ratio high while completed publications remain healthy? When is backlog truly alarming?
7. Why can't executor context propagation restore the parent trace when replaying after a restart?
8. What test proves real durability rather than merely proving a Java method can be called twice?

A solid retry implementation does not stop at "keep retrying until errors vanish." In Spring Modulith, reliability requires **recoverable publications**, **idempotent side effects under redelivery**, and **metrics that distinguish the right units**. Only by combining the module graph, Actuator, tracing, context propagation, and fault-injection tests can operations teams accurately assess the stability of interactions between application modules.
