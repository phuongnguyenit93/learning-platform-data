# Attempt Counts, Increasing Backoff Intervals, and Total Time Limits

## Lesson Objectives

In **Spring AMQP**, **RabbitTemplate** sends messages through exchanges, routing keys, and bindings to RabbitMQ queues; **@RabbitListener** processes messages asynchronously. When a dependency such as a database, shipping API, or payment gateway temporarily fails, consumers usually **retry** so they do not give up on a brief outage.

Yet retrying does not mean looping until success. A sound policy must answer **three distinct questions**:

1. **How many times to try?** For instance, at most **5 attempts** in total, including the initial run.
2. **How long to wait between two attempts?** For instance, **exponential backoff** starting at 500 ms, doubling up to an 8-second cap, optionally with **jitter**.
3. **How long is allowed in total?** For instance, work must finish or transition to recovery before a **10-second deadline**; this cannot be inferred from the attempt count alone.

This lesson belongs to the **Message Retries** chapter and uses **OrderCreated** and **OrderService → RabbitMQ → NotificationService** to illustrate **Spring Retry**, listener retries, ACK/NACK, dead-lettering, time limits, idempotency, and observability.

After this lesson, you will be able to:

- Distinguish an **attempt** from a **retry**, and understand **`maxAttempts`** accurately.
- Calculate exponential backoff schedules, `maxInterval`, and approximate total durations.
- Design a **retry budget** covering both attempt count and deadline, distinguishing **retry policy timeout** from **single-call timeout**.
- Configure **`RetryInterceptorBuilder`** for Spring AMQP, or **`RetryTemplate`** with **`CompositeRetryPolicy + TimeoutRetryPolicy`**.
- Choose **stateless/stateful retry**, in-container vs. broker-based retry, and avoid tight requeue hot loops.
- Route budget-exhausted messages to a **DLQ/parking queue** or durable recovery workflow.
- Test transient errors, permanent errors, broker failures, and duplicates after retries.

## 1. What Does Retry Solve, and What Does It Not Solve?

Suppose Order Service publishes **OrderCreated(eventId=e-101)** to exchange **orders.events**, routed to queue **notification.orders**. Notification Service consumes the event, updates data, and sends a notification.

~~~mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> X{"orders.events<br/>exchange"}
    X -->|"binding order.created"| Q[("notification.orders")]
    Q --> C["@RabbitListener<br/>Notification Service"]
    C --> DB[("Database")]
    C --> API["Email/API provider"]
    C -.->|"transient failure"| R["Bounded retry"]
    R -.->|"retry"| C
    R -->|"budget exhausted"| D[("DLQ / parking queue")]
~~~

Common failure cases:

| Case | Nature | Retryable? |
| --- | --- | --- |
| Database returns temporary timeout | Transient, recoverable | Yes, after backoff and within budget |
| External API returns HTTP 503 or rate limit | Transient/overload | Yes, respecting Retry-After and call limits |
| RabbitMQ connection just dropped | Infrastructure | Container handles connection recovery; business retry must distinguish |
| Syntactically invalid JSON | Permanent for the current message | Do not endlessly retry the same payload |
| Unsupported `schemaVersion` | Incompatible contract | Quarantine, fix producer/consumer, then replay |
| Tenant lacks permission for command | Permanent or needs investigation | Do not retry blindly |
| Email was sent yet response timed out | **Uncertain outcome** | Safe to retry only with idempotency/reconciliation |
| Message published twice due to lost publisher confirm | Duplicate event | Consumer must be idempotent; retry does not deduplicate |

**Retry does not fix malformed payloads, grant missing permissions, or guarantee exactly-once delivery.** Retry raises the odds of succeeding on recoverable failures while increasing traffic and duplication potential if left unchecked.

### Retries Can Happen at Multiple Layers

~~~text
Producer retry: RabbitTemplate republishes on send error / uncertain confirm
    ↓
Broker: queue delivers message to consumer
    ↓
Consumer local retry: Spring Retry re-invokes handler within one delivery
    ↓
Broker redelivery: NACK/requeue or channel drop causes redelivery
    ↓
Retry queue / scheduler: waits then moves message back to work queue
~~~

Each layer has **its own counter and state**. Never mistakenly add `maxAttempts` in Spring Retry together with RabbitMQ delivery counts or publisher retry counts.

## 2. Attempt Counts: `maxAttempts` Includes the Initial Attempt

This is a very common configuration mistake:

**maxAttempts=4** means **at most four total processing invocations**: initial run **#1** plus up to three retries **#2–#4**.

| maxAttempts | Initial attempt | Max retries after initial attempt |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 1 | 1 |
| 3 | 1 | 2 |
| 4 | 1 | 3 |
| 5 | 1 | 4 |

For a callback failing on every attempt:

~~~text
attempt #1: fail -> wait
attempt #2: fail -> wait
attempt #3: fail -> wait
attempt #4: fail -> maxAttempts exhausted, invoke recoverer
~~~

**No extra backoff wait occurs after the final attempt** once the retry policy is exhausted.

### Distinguishing `maxAttempts` from “maxRetries” Settings

Some older docs or newer APIs use **`maxRetries`**. Its phrasing can be confused with **`maxAttempts`**. When implementing, check **`RetryInterceptorBuilder.maxAttempts(int)`** and the documentation for your exact version; never assume from a property name that “5 retries” always means “5 attempts”.

### When Processing Succeeds Early

With **maxAttempts=5**, if attempt #2 succeeds, the system runs only **two** attempts. It does not always execute all five rounds.

If the failure belongs to a **non-retryable** group, the policy can stop right on the first attempt even with `maxAttempts` remaining.

## 3. Increasing Wait Intervals: Fixed, Exponential, and Jitter

Omitting backoff means retries fire back-to-back, piling load onto a dependency right when it is failing.

### 3.1. Fixed Backoff

With `initialInterval=1 second` and no multiplier:

~~~text
attempt 1 ──1s──> attempt 2 ──1s──> attempt 3 ──1s──> attempt 4
~~~

Predictable and suitable for some brief glitches, yet **multiple instances can synchronize retries** at once.

### 3.2. Exponential Backoff

Set:

- **initialInterval = 500 ms**
- **multiplier = 2.0**
- **maxInterval = 8,000 ms**
- **maxAttempts = 6**

For wait interval **k** (between attempt k and attempt k+1, starting at k = 1):

\[
d_k = \min(\text{maxInterval},\ \text{initialInterval}\times \text{multiplier}^{k-1})
\]

| After failed attempt | Wait before next attempt | Why? |
| --- | ---: | --- |
| #1 | 500 ms | Initial interval |
| #2 | 1,000 ms | 500 × 2 |
| #3 | 2,000 ms | 1,000 × 2 |
| #4 | 4,000 ms | 2,000 × 2 |
| #5 | 8,000 ms | Reached `maxInterval` |
| #6 | No wait | `maxAttempts` exhausted |

**Total sleep time alone** if all 6 attempts fail: **0.5 + 1 + 2 + 4 + 8 = 15.5 seconds**. This is **not yet total processing time**, because each attempt also executes code, waits on the database, network, and other overhead.

~~~mermaid
flowchart LR
    A1["Attempt 1"] -->|"0.5 s"| A2["Attempt 2"]
    A2 -->|"1 s"| A3["Attempt 3"]
    A3 -->|"2 s"| A4["Attempt 4"]
    A4 -->|"4 s"| A5["Attempt 5"]
    A5 -->|"8 s"| A6["Attempt 6"]
    A6 --> F["Success or recover"]
~~~

### 3.3. `maxInterval` Is Not `maxElapsedTime`

**maxInterval=8,000 ms** only caps **a single wait interval**; it does not cap total duration or number of attempts.

If more attempts remain, each subsequent wait can keep hitting the 8-second cap, growing total duration substantially.

### 3.4. Jitter: Preventing Many Consumers from Retrying Together

When RabbitMQ or the database recovers, dozens of instances may retry in lockstep at **0.5s → 1s → 2s → 4s**. They accidentally create a **thundering herd** against the dependency.

**Jitter** adds controlled randomness to wait intervals:

- **Full jitter:** random value between 0 and the computed delay.
- **Equal/proportional jitter:** keeps delay within a band, such as ±20% around the nominal value.
- **Decorrelated jitter:** computes delay from the previous interval within bounds.

Example formula using proportional jitter:

\[
d'_k = d_k \times U(0.8,\ 1.2)
\]

Where **U(a,b)** draws a random number between **a and b**. Apply **`maxInterval`** after jitter if you need an absolute ceiling on every wait.

**Jitter makes total duration non-deterministic upfront.** Therefore, total budgets should rely on **real elapsed time** (a deadline), not summing a fixed sleep schedule.

## 4. Total Time Limits: Why `maxAttempts` Alone Is Not Enough

Suppose **maxAttempts=5**, backoff **0.5s, 1s, 2s, 4s**, and each failing attempt takes **700 ms**.

| Attempt | Approx. start | Approx. end | Next wait |
| --- | ---: | ---: | ---: |
| #1 | 0.0s | 0.7s | 0.5s |
| #2 | 1.2s | 1.9s | 1.0s |
| #3 | 2.9s | 3.6s | 2.0s |
| #4 | 5.6s | 6.3s | 4.0s |
| #5 | 10.3s | 11.0s | None |

**Total elapsed time is ~11 seconds**, even though `maxAttempts` is only 5. If the business mandates an **8-second deadline**, attempt #5 **should not be started** under a well-controlled policy.

### 4.1. Two Independent Constraints

A responsible retry policy typically combines both:

- **Attempt budget:** at most **N** processing attempts.
- **Elapsed-time budget:** time from the first attempt until stopping does not exceed a time window or allowed business deadline.

There is also a critical third constraint:

- **Per-attempt timeout:** limit on a single DB/HTTP call; if one call hangs for 60 seconds, `maxAttempts=5` and tidy backoff mean nothing against a 10-second deadline.

Approximate total duration:

\[
T_{\text{total}} \approx \sum_{i=1}^{A} T_{\text{attempt},i}
+ \sum_{i=1}^{A-1} d_i + T_{\text{overhead}}
\]

Where **A** is actual attempts executed (never exceeding `maxAttempts`), **d_i** is the wait before the next attempt, and **overhead** covers serialization, logging, transactions, scheduling, and networking.

### 4.2. Callback Deadline Differs from Whole-Event Deadline

| Scope | Example | Who manages it? |
| --- | --- | --- |
| **Single API call** | 1-second HTTP timeout | HTTP client / DB driver |
| **Single Spring Retry session** | Multiple attempts within 6 seconds | `RetryTemplate`/`RetryPolicy` |
| **Single queue message delivery** | Handler allowed 8 seconds | Listener pipeline and workload |
| **Full event lifecycle** | Event must finish before delivery cutoff | DB/job state, durable deadline |
| **Entire workflow** | Order → payment → notification within 5 minutes | Workflow/saga/orchestrator |

**TimeoutRetryPolicy** or a deadline inside **`RetryTemplate`** normally **starts when the retry context opens** and can start anew on another delivery. It **does not automatically bound time across broker redeliveries or restarts**.

If the requirement states “this event must escalate to manual handling after 2 minutes even if the consumer restarted multiple times,” persist **`firstFailureAt/deadlineAt`** durably (or use a validated message contract) and check it on every attempt.

### 4.3. Not a Preemptive Kill Switch

**TimeoutRetryPolicy** checks elapsed time when deciding **whether to permit the next attempt**; it **does not abort a stuck HTTP request** and does not guarantee waking a sleep on the exact millisecond the deadline expires.

For strict total deadlines, add timeouts on **dependency clients**, supported cancellation hooks, check **remaining budget before each attempt**, and handle insufficient remaining time cleanly.

## 5. Stopping Rules Combining Attempts, Error Type, and Deadline

A sound retry decision needs a clear order of checks:

~~~mermaid
flowchart TD
    S["Attempt failed"] --> E{"Permanent error?"}
    E -->|"Yes"| P["Do not retry<br/>DLQ/parking/manual"]
    E -->|"No"| N{"Reached maxAttempts?"}
    N -->|"Yes"| P
    N -->|"No"| T{"Deadline passed?"}
    T -->|"Yes"| P
    T -->|"No"| B["Compute exponential backoff + jitter"]
    B --> W{"Enough time left<br/>for sleep + attempt?"}
    W -->|"No"| P
    W -->|"Yes"| SL["Wait bounded interval"]
    SL --> R["Next attempt"]
    R --> S
~~~

A conceptual algorithm:

~~~text
maxAttempts  = 5
initialDelay = 500ms
multiplier   = 2
maxDelay     = 8s
deadlineAt   = firstFailureAt + 10s

if error is permanent:
    STOP_AND_QUARANTINE
else if attempts >= maxAttempts:
    STOP_AND_QUARANTINE
else if now >= deadlineAt:
    STOP_AND_QUARANTINE
else:
    delay = min(maxDelay, initialDelay * 2^(attempts - 1))
    delay = applyJitter(delay)
    remaining = deadlineAt - now

    if remaining < delay + minimumTimeForNextAttempt:
        STOP_AND_QUARANTINE
    else:
        scheduleNextAttempt(now + delay)
~~~

**minimumTimeForNextAttempt** is a design estimate/guard to avoid scheduling an attempt with no chance of finishing before the deadline. It is not a built-in RabbitMQ API. For ultra-strict deadlines, pass **remaining** into each DB/HTTP call timeout while recognizing that not all libraries support immediate cancellation.

### Permanent vs. Transient Must Be Classified Before Computing Backoff

Never retry a schema-invalid message 5 times across 15 seconds of sleeping. Conversely, a 300 ms DB disconnect may resolve after one brief wait. Error classes are typically identified via **exception class**, **error code**, and business contracts—never solely by matching exception message strings.

## 6. Spring AMQP: Listener Retries via `RetryInterceptorBuilder`

For synchronous **@RabbitListener** endpoints, Spring AMQP integrates Spring Retry via a **RetryOperationsInterceptor** attached to the container's **advice chain**.

Example targeting **Spring Boot 3.x + Spring AMQP 3.x**, assuming **spring-boot-starter-amqp** and **Spring Retry** on the classpath.

### 6.1. Spring Retry with Attempt Count and Exponential Backoff

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NotificationRetryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory notificationListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(5)
                        .backOffOptions(500L, 2.0, 8_000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }
}
~~~

**Reading the configuration accurately:**

- **stateless()**: retries multiple times **within the same interceptor invocation**, simple when no outer transaction needs rolling back.
- **maxAttempts(5)**: at most **5 processing executions**, including the initial run.
- **backOffOptions(500L, 2.0, 8_000L)**: waits of **0.5 → 1 → 2 → 4 seconds** across five attempts; 8 seconds caps each interval if more attempts were configured.
- **RejectAndDontRequeueRecoverer**: once retries exhaust, emits **reject without requeue** so RabbitMQ can dead-letter the message if the queue has a DLX configured.
- **AUTO**: container ACKs when processing/recovery counts as complete; when the recoverer throws reject, it follows the reject branch instead of normal ACK.

**This example does not yet enforce a total time limit.** Even with only 5 attempts, if each attempt times out after 20 seconds, total elapsed time grows large. Later sections add **elapsed-time policies** and per-dependency timeouts.

### 6.2. Listener Executing Business Logic

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    private final NotificationService service;

    public NotificationConsumer(NotificationService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "notification.orders",
            containerFactory = "notificationListenerFactory")
    public void onOrderCreated(OrderCreated event) {
        service.processIdempotently(event);
    }
}
~~~

**OrderCreated** and **NotificationService** are application-defined business components. To receive JSON DTOs, the listener needs a matching **JSON `MessageConverter`** on the factory (or annotation converter) aligned with the publisher's contract. Without a converter, the snippet will not decode JSON bodies as intended.

**Do not swallow errors and return:** if the service catches exceptions, logs them, and neither rethrows nor persists a durable recovery job, the interceptor treats the attempt as successful and the container may ACK.

### 6.3. Listener Retry Is Not Broker Redelivery

With a **stateless interceptor**, a message can be processed 5 times **before the container decides ACK/NACK on a single delivery**. RabbitMQ does not necessarily redeliver the message five times. Therefore:

- **Interceptor retry attempt count** differs from broker delivery count.
- **`redelivered` flag** can remain `false` across all local retries.
- **`x-death`** does not increment during those internal retries.
- During sleep/backoff, the consumer thread may remain occupied; factor this into throughput and concurrency sizing.

## 7. Spring Boot YAML: Simple Retry Configuration

Spring Boot supports configuring retries on Boot-managed listener containers.

~~~yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 5
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 8s
~~~

On Spring Boot 3.x versions supporting these properties, this configures **`maxAttempts` + exponential backoff** on the listener. This **does not** configure publisher retries; producers use **`spring.rabbitmq.template.retry`**.

**Check post-exhaustion recovery:** some default mechanisms may **log and consume/discard** messages after recovery handles the exception, rather than routing them to a DLQ. If you want broker dead-lettering, configure a **reject-without-requeue recoverer** or explicit error handling. Never assume enabling retry with a DLX guarantees exhausted messages land in the DLQ.

**Limitations of the YAML above:** there is no single built-in property in this block enforcing a **per-event total deadline** or **per-attempt HTTP/DB timeout**. If total bounds are needed, enforce them in code and/or durable state.

**Note:** If you define your own custom **`notificationListenerFactory`** and advice chain as in section 6, these Boot properties do not automatically apply to your custom factory. Avoid accidentally enabling both **Boot retry** and a **custom interceptor** in the same pipeline, which would multiply attempts.

## 8. Limiting Elapsed Time in Spring Retry

Spring Retry provides **`TimeoutRetryPolicy`** to bound how long a **retry context** may keep retrying, and **`CompositeRetryPolicy`** to combine it with **`SimpleRetryPolicy`** (attempt count).

### 8.1. Example Combining Attempt Count and Elapsed-Time Policy

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.RetryPolicy;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.CompositeRetryPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.policy.TimeoutRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class OrderRetryBudgetConfiguration {

    @Bean
    RetryTemplate orderRetryTemplate() {
        SimpleRetryPolicy attemptPolicy = new SimpleRetryPolicy();
        attemptPolicy.setMaxAttempts(5);

        TimeoutRetryPolicy timePolicy = new TimeoutRetryPolicy();
        timePolicy.setTimeout(7_000L); // 7 seconds from opening the retry context.

        CompositeRetryPolicy combined = new CompositeRetryPolicy();
        combined.setOptimistic(false); // AND: every policy must allow retrying.
        combined.setPolicies(new RetryPolicy[] {
                attemptPolicy, timePolicy
        });

        ExponentialBackOffPolicy backOff = new ExponentialBackOffPolicy();
        backOff.setInitialInterval(500L);
        backOff.setMultiplier(2.0);
        backOff.setMaxInterval(8_000L);

        RetryTemplate template = new RetryTemplate();
        template.setRetryPolicy(combined);
        template.setBackOffPolicy(backOff);
        return template;
    }
}
~~~

**Key explanations:**

1. **`SimpleRetryPolicy`** bounds **total times the retry callback can be invoked**.
2. **`TimeoutRetryPolicy`** only permits another attempt while **the retry context has not timed out**.
3. **`CompositeRetryPolicy.setOptimistic(false)`** combines policies with **AND**: if any policy disallows continuation, retrying stops.
4. **`ExponentialBackOffPolicy`** governs sleep duration, not whether attempts or deadline remain.
5. **7 seconds is the lifespan of one retry context**, and does not automatically persist across restarts or new broker redeliveries.

**`TimeoutRetryPolicy` is not a watchdog:** it does not abort an already slow DB query or HTTP request. Nor does it guarantee stopping at the exact 7-second mark if already mid-attempt or in an uninterrupted sleep. For strict deadlines, pair it with per-dependency timeouts and check remaining time before sleeping/attempting.

### 8.2. Using `RetryTemplate` in a Handler with Explicit Recovery

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

@Service
public class RetryingOrderProcessor {
    private final RetryTemplate retryTemplate;
    private final OrderService orderService;

    public RetryingOrderProcessor(
            RetryTemplate orderRetryTemplate,
            OrderService orderService) {
        this.retryTemplate = orderRetryTemplate;
        this.orderService = orderService;
    }

    public void process(OrderCreated event) {
        retryTemplate.execute(
                context -> {
                    orderService.processIdempotently(event);
                    return null;
                },
                context -> {
                    // Budget exhausted -> AUTO container rejects without requeue.
                    throw new AmqpRejectAndDontRequeueException(
                            "Order processing retry budget exhausted",
                            context.getLastThrowable());
                });
    }
}
~~~

The listener invokes **`retryingOrderProcessor.process(event)`** and **does not also attach another listener retry interceptor to the same flow**, avoiding stacked retry layers with hard-to-control attempt counts.

**`OrderService`** is an application-defined business interface/class. The example demonstrates budget-exhaustion handling; it omits **transient/permanent exception filtering** and **per-call timeouts**, which should be added in real systems.

### 8.3. Only Retry Recoverable Errors

A default `SimpleRetryPolicy` may retry many exception types. In real applications, classify **by exception type** (and cause chain) so **`InvalidOrderSchemaException`** or **`AuthorizationException`** does not waste 7 seconds before failing anyway.

Spring Retry provides **`ExceptionClassifierRetryPolicy`** or **`SimpleRetryPolicy`** with configured retryable exceptions and cause traversal. Spring AMQP commonly wraps listener exceptions in **`ListenerExecutionFailedException`**, so any retry interceptor outside the method must inspect deeper causes rather than matching only the top-level wrapper class.

A reasonable policy:

| Error | Retryable? | Reason |
| --- | --- | --- |
| **`TransientDataAccessException`** | Yes | DB may recover |
| **`SocketTimeoutException`** from dependency | Depends | Outcome may be uncertain; needs idempotency |
| **`HTTP 429`** | Conditionally | Respect `Retry-After` and rate limits |
| **`HTTP 503`** | Yes | Transient outage |
| **`IllegalArgumentException`** from bad schema | No | Retrying the same message will not fix data |
| **`MessageConversionException`** | No | Body/type headers need fixing |
| **`AccessDeniedException`** from fixed policy | No | Permissions or data need fixing |
| **`BusinessRuleRejectedException`** | Usually no | Business decision is already clear |

Never classify a “timeout” on **payment/charge** calls as completely safe to replay if the provider may have executed the request. For APIs with side effects, always use **idempotency keys**, durable state, and reconciliation on uncertain outcomes.

## 9. Total Event Time Across Multiple Deliveries: Needs Durable Storage

A **`maxAttempts=5`** limit in Spring Retry applies to **one retry context/invocation**; it does not count across broker redeliveries or process restarts.

Consider this scenario:

~~~text
T0  Broker delivers eventId=e-101 -> consumer A
T1  Spring Retry runs 5 attempts, exhausts budget, message requeues
T2  Broker redelivers e-101 -> consumer B, fresh retry context
T3  Consumer B gets 5 attempts again
T4  Broker connection resets -> consumer C receives it again
...
~~~

Without a durable cap, **`maxAttempts=5` can still produce many executions globally**.

### 9.1. Designing Durable Retry State

An illustrative table:

~~~sql
CREATE TABLE consumer_retry_state (
    consumer_name       VARCHAR(100) NOT NULL,
    event_id            VARCHAR(100) NOT NULL,
    first_failure_at    TIMESTAMPTZ NOT NULL,
    deadline_at         TIMESTAMPTZ NOT NULL,
    total_attempts      INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMPTZ,
    status              VARCHAR(32) NOT NULL,
    last_error          TEXT,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

**`consumer_name + event_id`** separates independent consumer groups. If both Notification and Analytics process the event, they should not share a single state row where one blocks the other.

Dispatcher/worker flow:

1. Store **`firstFailureAt`, `deadlineAt`** on the very first failure; never reset them on restart.
2. When re-receiving the event, lock/claim state so two instances cannot increment `totalAttempts` concurrently.
3. If **`now >= deadlineAt`** or **`totalAttempts >= maxTotalAttempts`**, transition to **`NEEDS_ATTENTION/QUARANTINED`**.
4. Compute the next delay with cap + jitter, **never scheduling `nextAttemptAt` past `deadlineAt`**.
5. Mark **`COMPLETED`** only after business effects commit or the follow-up job is durably persisted.
6. Use an **idempotency key** to handle broker or publisher redeliveries.

This is a **cross-delivery** design. Never use an in-JVM **`static AtomicInteger`** to bound total attempts: it resets on restart and does not coordinate across instances.

### 9.2. Message TTL Is Not a Business Processing Deadline

RabbitMQ **message TTL** can expire messages **waiting in a queue** and dead-letter them. However:

- TTL does not tell the broker to abort a handler already holding a delivery when a business deadline expires.
- A retry queue's TTL controls **queue wait time**, not the event's `deadlineAt`.
- An event can leave the retry queue after TTL yet still wait behind a work queue backlog.
- Total duration must sum **queue wait, processing, backoff, redelivery, and outbound calls**.

If a business SLA starts when **an order is created**, persist **`occurredAt/deadlineAt`** in a reliable record and check it before executing external side effects, not merely before scheduling.

## 10. Local Retry, Broker Retry, and Delayed Retry Differ

| Option | Where does waiting happen? | Holds consumer thread? | Budget across restarts | Notes |
| --- | --- | --- | --- | --- |
| **`RetryTemplate` inside listener** | In JVM via sleep/backoff | Usually **yes** | No, unless state is persisted manually | Easy for brief outages and a few attempts |
| **Immediate NACK/requeue** | Broker redelivers quickly | No handler sleep | No built-in `maxAttempts` | Easily creates a hot loop |
| **TTL retry queue + DLX** | Message waits on broker | Does not hold local thread | Durable queues per config | Needs delay tiers or scheduler; avoid cycles |
| **Durable DB scheduler** | DB stores `nextAttemptAt` | Does not hold local thread | Yes, when designed properly | More complex; enforces whole-event deadlines easily |
| **Native delayed retry on supported quorum queues** | Broker tracks delay state | Does not hold local thread | Per broker feature | May use **linear backoff**, not necessarily exponential |

### 10.1. Local Retry: For Brief Glitches

Example: a transaction hits a single deadlock or the database stalls for 200 ms. A short local retry in the listener can succeed quickly without routing messages across queues.

Drawback: sleep time **occupies a consumer slot**, lowering throughput and raising `unacked` counts while the broker awaits ACK.

### 10.2. Retry Queue: For Longer Waits

Example: an email provider returns 503 and needs 30 seconds or several minutes. Tying up a listener thread sleeping that long is usually undesirable. You can:
- reject/dead-letter to a retry queue with TTL;
- when TTL expires, DLX routes back to the work queue;
- or have the application republish with **publisher confirms** and a durable schedule.

~~~mermaid
flowchart LR
    W[("work queue")] --> C["Consumer"]
    C -->|"transient error, move to retry"| R[("retry queue<br/>TTL / delayed delivery")]
    R -->|"expired, DLX"| X{"return exchange"}
    X --> W
    C -->|"exceeded maxAttempts / deadline"| D[("parking DLQ")]
~~~

This diagram is a pattern; **drawing it does not make it work automatically**. You must declare exact exchanges, bindings, queues, TTLs, and dead-letter rules, prevent unbounded DLX cycles, and design a quarantine exit.

### 10.3. Native Quorum Delayed Retry: Check Versions

**RabbitMQ 4.3+** supports **delayed retry for quorum queues** with broker configuration options; native backoff in this feature is **linear with delivery count**, **not Spring Retry's 2^n exponential backoff**. When using it, verify queue type, broker version, **`x-delayed-retry-type`**, min/max delays, and return/failure semantics.

Do not apply quorum-specific arguments to **classic queues or stream queues** expecting identical behavior.

### 10.4. Be Careful with `x-death` and `retry_count`

**`x-death`** is updated by the broker during dead-lettering; it **does not count local retries** and does not replace DB attempt counters.

Starting in **Spring AMQP 3.2**, **`retry_count`** in `MessageProperties` helps application-driven republish flows, because **RabbitMQ 4.0** does not trust client-supplied **`x-death`** values as authentic broker history. When retrying across deliveries, establish who owns the counter, when it increments, and guard against spoofing or resets across requeues/restarts.

## 11. After the Budget Runs Out: What Should Happen to the Message?

**Exhausting attempts or hitting a deadline does not mean deleting business data.** Define a safe terminal state for each event type.

### 11.1. Recoverers and the Path to the DLQ

In Spring AMQP, a **`MessageRecoverer`** handles the message once Spring Retry exhausts attempts:

| Recoverer / behavior | Result |
| --- | --- |
| **`RejectAndDontRequeueRecoverer`** | Signals reject without requeue; broker dead-letters **if queue has a valid DLX** |
| **`RepublishMessageRecoverer`** | App publishes a new message to an error exchange/queue | Not automatic broker DLX; requires tracking the publish |
| **`RepublishMessageRecovererWithConfirms`** | Republishes with publisher confirms in supported versions | Reduces message-loss risk when republishing |
| Recoverer merely **logs and returns** | Container may treat error as handled and ACK | Message will not enter a DLQ by default |
| No proper recoverer | Depends on defaults, container error handler, and reject/requeue | Should not rely on implicit defaults for critical data |

**An ACK because the recoverer “handled” the error does not mean the email or business DB succeeded.** If the recoverer durably persists the failure into a parking queue/DB before returning, ACKing may make sense. If it only logs, you can silently lose processing accountability.

### 11.2. Status Tiering

A typical design includes:
- **PENDING**: ready to process.
- **RETRY_SCHEDULED**: transient failure with remaining budget.
- **IN_PROGRESS**: claimed by a worker.
- **COMPLETED**: business effect committed.
- **QUARANTINED/NEEDS_ATTENTION**: budget exhausted, permanent failure, or needs operator intervention.
- **EXPIRED**: business deadline passed per explicit policy.

Failure records should include **`eventId`, `consumerName`, error category, `totalAttempts`, `firstFailureAt`, `deadlineAt`, `lastAttemptAt`** and only necessary non-sensitive metadata.

**DLQs require an operational process**: alerts, root-cause investigation, controlled replay after code/schema fixes, stable `eventId` preservation, and idempotency protection.

## 12. How Do Retry, ACK, and Idempotency Work Together?

In **`AcknowledgeMode.AUTO`**:

1. Listener receives the message while the broker keeps the delivery **unacked**.
2. Retry interceptor can re-invoke the handler multiple times within one delivery.
3. Handler succeeds: container ACKs per policy.
4. Retries exhaust: recoverer/container decides ACK, reject without requeue, or requeue.
5. If the connection drops before ACK reaches the broker, the message can be redelivered.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring Listener
    participant D as Database
    B->>C: deliver OrderCreated(e-101)
    C->>D: attempt 1 (timeout)
    D--xC: timeout
    Note over C: backoff 500ms
    C->>D: attempt 2
    D-->>C: COMMIT success
    C--xB: ACK lost due to connection drop
    B->>C: redeliver e-101
    C->>D: fresh attempt on new delivery
    D-->>C: duplicate eventId, no-op
    C-->>B: ACK
~~~

**Even after a local retry succeeds, the message can still redeliver** if the ACK is lost. If each retry issues a new payment, side effects can duplicate.

### 12.1. Transactional Idempotency

A minimal PostgreSQL table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentOrderProcessor {
    private final JdbcTemplate jdbc;
    private final OrderProjectionRepository repository;

    public IdempotentOrderProcessor(
            JdbcTemplate jdbc,
            OrderProjectionRepository repository) {
        this.jdbc = jdbc;
        this.repository = repository;
    }

    @Transactional
    public void process(OrderCreated event) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "notification-projection", event.eventId());

        if (inserted == 0) {
            return; // Do not repeat DB side effects.
        }

        repository.apply(event);
    }
}
~~~

**`OrderProjectionRepository`** must be implemented by your application. The `processed_events` row and the projection change **must share the same database transaction**; if `repository` fails, the transaction rolls back the processed marker too.

### 12.2. External Side Effects

Sending emails, charging payments, or firing webhooks outside the DB cannot be rolled back by a local DB transaction alone. A timeout does not clarify whether the API finished. Therefore:
- create a **notification/payment job** with a stable `eventId`/idempotency key;
- pass provider idempotency keys where supported;
- persist job status to reconcile uncertain outcomes;
- never retry a payment charge as if it were a harmless pure function.

**Retry with backoff is not a substitute for idempotency.**

## 13. Sizing: Calculating Total Time and Capacity

Suppose a consumer has:
- **`maxAttempts=5`**
- **`initialInterval=500 ms`**
- **`multiplier=2`**, **`maxInterval=8 s`**
- **per-attempt timeout=1 s**
- **retry session deadline=10 s**

If every attempt uses the full 1 second, the theoretical schedule without an elapsed limit is:

| Attempt | Start | End | Delay before next |
| --- | ---: | ---: | ---: |
| #1 | 0s | 1s | 0.5s |
| #2 | 1.5s | 2.5s | 1s |
| #3 | 3.5s | 4.5s | 2s |
| #4 | 6.5s | 7.5s | 4s |
| #5 | 11.5s | 12.5s | — |

With a **10-second deadline**, attempt #5 would start too late. The policy may stop after attempt #4 or on a timeout check depending on implementation. **Never promise an SLA that total runtime strictly cannot exceed 10 seconds** based solely on `TimeoutRetryPolicy`.

### Impact on Throughput

With **`concurrency=4`** and every consumer sleeping in a 4-second backoff, all four slots can temporarily stop accepting new work. Meanwhile, `ready` queue depth grows and `unacked` holds already-delivered messages.

| Symptom | Likely cause |
| --- | --- |
| `ready` climbs, threads mostly sleeping | Local backoff holds consumers too long |
| `unacked` rises and ACK rate drops | Slow listener, high prefetch, or long retries |
| DB CPU spikes right as dependency recovers | Retry storm lacking jitter |
| Many messages enter DLQ during a long outage | Budget too short for the recovery window |
| High P99 latency despite few attempts | Per-attempt timeout too high |
| Same `eventId` produces multiple side effects | Missing idempotency |
| Attempt budget hit often while deadline has plenty left | Need to inspect error types/retry policy |

### When to Move from Local Retry to Delayed Retry?

There is no universal threshold across all systems. Practical guidance:
- Outages of **hundreds of milliseconds to a few seconds**, fast handlers, small attempt counts: local retry makes sense.
- Outages of **tens of seconds to minutes**, with many competing messages: use broker delays or a durable scheduler to free consumer threads.
- **Long/unknown recovery windows**: quarantine or durable work queues with retry schedules, alerts, and operator policies.

## 14. Observing Retry Budgets and Verifying SLAs

Track distinct metrics:

| Metric | Definition | What is it for? |
| --- | --- | --- |
| **`retry_attempt_total`** | Total handler executions due to retries | Measure retry amplification |
| **`retry_exhausted_total`** | Exhausted attempt or elapsed budgets | Spot prolonged failures |
| **`retry_delay_seconds`** | Wait interval between attempts | Verify backoff/jitter |
| **`event_age_seconds`** | Elapsed time since event creation | Monitor business deadlines |
| **`event_deadline_missed_total`** | Events exceeding processing deadlines | SLA alerting |
| **`dependency_timeout_total`** | DB/HTTP timeouts per dependency | Identify bottlenecks |
| **`listener_processing_seconds`** | Processing duration per attempt | Tune timeouts and concurrency |
| **`queue_ready` / `queue_unacked`** | Backlog and unACKed deliveries | Assess impact of sleep/backoff |
| **DLQ depth** | Events hitting budget or permanent failure | Needs operator attention |
| **`duplicate_event_total`** | Previously processed `eventId` seen again | Measure redelivery/publisher retries |
| **`publisher_confirm_nack` / `return`** | Publish-side failures | Avoid confusing with consumer retries |

A structured retry log should include **`eventId`, `consumerName`, `deliveryId` (if helpful for diagnostics), `attemptNumber`, `maxAttempts`, `elapsedMs`, `deadlineAt`, `nextDelayMs`, `errorCategory`, `decision`**. Never log raw payloads containing personal data.

**Distinguish wall-clock vs. monotonic time:** inside a single JVM, measuring elapsed durations with a monotonic source is resilient against system clock jumps; for durable `deadlineAt` across processes, store UTC timestamps and account for potential clock skew between nodes.

### Quantitative Alerts

For a service expected to process events within 30 seconds:
- alert when **`oldest pending event > 20 seconds`**;
- alert when **`deadline missed > 0`** within the observation window;
- alert when **`retry_attempt_total` spikes while successes do not grow**;
- alert when **DLQ depth** climbs or jobs remain unclaimed.

These are **illustrative thresholds** and must be tuned to your actual SLA, traffic, and workload type.

## 15. Testing Policies with Controlled Fault Injection

### Exercise 1 — Counting `maxAttempts` Accurately

Configure **`maxAttempts=4`** with a handler that always throws a retryable exception. Record method invocations and verify **at most four attempts** execute, not five. Then make attempt #2 succeed and confirm no further attempts run.

### Exercise 2 — Computing an Exponential Schedule

Pick **`initialInterval=200 ms`**, **`multiplier=3`**, **`maxInterval=1,000 ms`**, **`maxAttempts=6`**. Compute waits: **200, 600, 1,000, 1,000, 1,000 ms**; totaling **3.8 seconds** if all six attempts fail. Measure real elapsed time and explain variance from overhead/scheduling.

### Exercise 3 — Deadline Independent of Attempt Count

Simulate each attempt taking 700 ms, using waits **0.5, 1, 2, 4 seconds** and **`maxAttempts=5`**. With an **8-second deadline**, determine which attempts can start and finish within budget. Why is `maxAttempts=5` insufficient to bound total elapsed time?

### Exercise 4 — `TimeoutRetryPolicy` Does Not Abort an HTTP Call

Create a callback invoking a mock HTTP client that hangs for 20 seconds, with **`RetryTemplate` timeout policy=5 seconds**. Observe behavior and add a 1-second client timeout. Explain the difference between **retry context timeout** and **per-attempt timeout**.

### Exercise 5 — Poison Message

Publish malformed JSON using a JSON converter and listener retry policy. Show why permanent errors should not sleep through multiple backoffs. Configure an error handler/recoverer to reject without requeue and inspect the DLQ on the test queue.

### Exercise 6 — Internal Retry vs. Redelivery

Use stateless Spring Retry **`maxAttempts=3`**. Within one delivery, make the handler fail twice and succeed on the third try. Record **retry attempt count**, **RabbitMQ `redelivered` flag**, and **`x-death`**. Why do three attempts not mean three broker deliveries?

### Exercise 7 — Backoff with Jitter

Run 20 mock consumers receiving HTTP 503 simultaneously. Compare a fixed retry schedule against a jittered schedule. Count concurrent requests at recovery checkpoints and explain how jitter mitigates thundering herds.

### Exercise 8 — Cross-Delivery Budget

Persist **`firstFailureAt`, `deadlineAt`, `totalAttempts`** in the DB. Intentionally restart the worker after one local retry session and continue. Verify total attempts do not reset on restart, and expired events transition to `QUARANTINED`.

### Exercise 9 — Idempotency After a Lost ACK

Have the handler commit to the DB and drop the connection before ACK. When the broker redelivers, the consumer detects `eventId` was already processed via a unique constraint, skips side effects, and ACKs safely. Compare whether capping `maxAttempts` alone prevents duplicate effects.

### Exercise 10 — Choosing an Architecture for a Long Outage

Suppose an email provider suffers a **10-minute outage**, Notification Service has **50 consumers**, and hundreds of thousands of messages arrive. Propose very brief local retries, broker delayed retries/durable scheduler, SLA budgets, DLQs, idempotency, and dashboards. Explain why sleeping 50 threads for minutes is a poor choice.

## 16. Self-Assessment Questions

1. With `maxAttempts=5`, what is the maximum number of additional retries after the initial attempt?
2. What wait sequence does exponential backoff **`initial=500ms, multiplier=2, maxInterval=4s`** produce?
3. Is **`maxInterval`** the same as **`maxElapsedTime`**?
4. Why must total processing time include both **attempt durations** and **sleep/backoff**?
5. Can `TimeoutRetryPolicy` interrupt a JDBC query stuck for 60 seconds?
6. Why is `CompositeRetryPolicy` with **AND** logic suited when you need both attempt and elapsed-time limits?
7. Why does `maxAttempts` on one stateless retry context not cap total broker redeliveries?
8. Does internal local retry increment **`x-death`**? When does `x-death` change?
9. When should you use **`RejectAndDontRequeueRecoverer`**? Does it create a DLQ automatically?
10. Why can a recoverer that only logs and returns cause the message to be ACKed instead of dead-lettered?
11. Why might an HTTP timeout on a payment API require an idempotency key?
12. When should you switch from local backoff to a retry queue or durable scheduler?
13. Does **RabbitMQ 4.3 quorum delayed retry** default to 2^n exponential backoff like Spring Retry?
14. Why must `deadlineAt` be persisted outside the JVM if SLAs must survive restarts?
15. Which metrics reveal that an outage triggered a retry storm?
16. If an event already committed to the DB yet the ACK was lost, does capping `maxAttempts` prevent duplicate writes?
17. What should happen to an event that exhausted both attempts and deadline yet still needs investigation?
18. Should you enable both Boot listener retry and a custom listener retry interceptor on the same endpoint? Why or why not?

## 17. Official References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retries, stateless/stateful, recoverers, dead-lettering, and exception classification.
- [Spring AMQP 3.2 API — RetryInterceptorBuilder](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): `maxAttempts`, `backOffOptions`, `retryOperations`, and recoverers.
- [Spring Retry 2.0 — TimeoutRetryPolicy API](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/TimeoutRetryPolicy.html): timeout within one retry context; does not forcibly abort callbacks.
- [Spring Retry — CompositeRetryPolicy API](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/CompositeRetryPolicy.html): combining multiple `RetryPolicy` conditions.
- [Spring Retry — ExponentialBackOffPolicy API](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialBackOffPolicy.html): `initialInterval`, `multiplier`, and `maxInterval`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): fatal conversion and reject semantics.
- [Spring Boot — AMQP Support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): listener/template retry properties and factory configuration.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, redelivery, and publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject, TTL, DLX, `x-death`, and dead-letter limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery-limit`, version-specific delayed retry, and quorum semantics.

---

**Remember:** A reliable retry policy must control **three distinct things**: **`maxAttempts`** (total processing runs, including the first), **backoff** (increasing waits with cap/jitter), and **total deadline** (elapsed-time/SLA cap). **`maxAttempts` does not cap time**, **`maxInterval` is not `maxElapsedTime`**, and **`TimeoutRetryPolicy` does not abort a hung attempt**. With Spring AMQP, choose the right **stateless/stateful retry, recoverer, ACK/NACK, and DLQ**, and persist **durable deadlines across redeliveries/restarts** when business rules require them. **Retry does not replace idempotency**: messages can still be redelivered or reprocessed even after one attempt already succeeded.
