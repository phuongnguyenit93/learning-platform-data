# Executor for Listeners in Spring Modulith

## 1. The executor determines how an asynchronous listener is executed

In a modular architecture, events let a publishing module avoid directly calling every receiving module. For example, Orders confirms a payment and publishes an `OrderPaid` event. Notifications listens to the event to create an email-sending request; Loyalty listens to the same event to calculate points. Both tasks can run **after the payment transaction commits**, without having to block the payment request.

Spring Modulith provides `@ApplicationModuleListener` to express this interaction. That annotation combines **`@Async`**, **`@TransactionalEventListener`**, and **`@Transactional(propagation = REQUIRES_NEW)`**. Yet to truly process asynchronously and safely, the application still must care about the **executor**: the component that accepts tasks, queues them, allocates threads, and handles load beyond capacity.

The executor does not define the meaning of an event. `OrderPaid` remains the fact "the order has been paid" according to Orders' rules. The executor only decides **when and on which resources** the listener's logic runs. Consequently, executor choices impact throughput, latency, database resources, overload failures, and failure recovery.

This lesson belongs to the **Synchronous and Asynchronous** section of `SPRING_MODULITH_APPLICATION_EVENTS`, focusing on configuring executors for event listeners, choosing between synchronous and asynchronous execution, transaction boundaries, error handling, and testing strategies.

### Learning Outcomes

After this lesson, you will be able to:

- Explain the differences between a synchronous listener, an after-commit listener, and an asynchronous listener.
- Determine which executor `@Async` uses and enable asynchronous method execution with `@EnableAsync`.
- Configure a dedicated `ThreadPoolTaskExecutor` with thread counts, queue capacity, and a rejection policy.
- Use a named executor for a listener while preserving post-commit and new-transaction semantics.
- Size pools appropriately for CPU, I/O, DB limits, and event load.
- Design backpressure, shutdown, retries, idempotency, and incomplete publication monitoring.
- Test that listeners run after commit and complete independently without relying on fixed `Thread.sleep` calls.

## 2. Separating three decisions: timing, thread, and transaction

Three **separate** questions must be answered when configuring a listener:

| Question | Decision | Common mechanism |
| --- | --- | --- |
| **When to process?** | Immediately at publish time or after the source transaction commits? | `@EventListener`, `@TransactionalEventListener` |
| **Where to run?** | On the publisher's calling thread or an executor thread? | `@Async`, `@EnableAsync`, `TaskExecutor` |
| **In which transaction to write data?** | Should a new transaction dedicated to the consumer be used? | `@Transactional(propagation = REQUIRES_NEW)` |

Do not assume "`@TransactionalEventListener` is definitely async": this annotation defaults to listening in the `AFTER_COMMIT` phase, yet **does not switch threads on its own**. Conversely, `@Async` does not wait for commit on its own. If you put `@Async` on a plain `@EventListener`, the task may be submitted to the executor **before the publisher's transaction commits**, leading to reading unconfirmed state or even executing side effects for a transaction that later rolls back.

~~~mermaid
flowchart LR
    A["Publisher updates Order"] --> B["publish OrderPaid"]
    B --> C["Orders TX COMMIT"]
    C --> D["AFTER_COMMIT callback"]
    D --> E["Executor receives task"]
    E --> F["Listener processes in new TX"]
~~~

The diagram above illustrates the recommended configuration for cross-module side effects that can execute independently. With a synchronous `@EventListener`, the listener typically runs right at publish time; with a non-async `@TransactionalEventListener`, the callback runs after commit but still on the thread processing the source transaction.

## 3. Comparing three listener patterns

### 3.1. Standard synchronous listener

~~~java
@Component
public class AuditListener {

    @EventListener
    public void on(OrderPaid event) {
        auditService.record(event);
    }
}
~~~

With Spring's default `SimpleApplicationEventMulticaster` without a custom executor, a plain listener runs synchronously on the event-publishing thread. The caller must wait for it to finish; exceptions can propagate back to the publisher. If the publisher method is inside a transaction, the listener may be invoked before commit.

This pattern can make sense for short logic that intentionally needs to run in the current context. It should not be the default for emails, HTTP APIs, or long-running tasks that only make sense after commit.

### 3.2. Post-commit yet synchronous listener

~~~java
@Component
public class AccountingListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPaid event) {
        accountingService.onPaid(event);
    }
}
~~~

Processing is deferred until after the transaction that published the event commits. Without `@Async`, this does not switch to an executor thread. Furthermore, **`AFTER_COMMIT` does not automatically open a new write transaction**: if the consumer needs to persist state independently, explicitly open an appropriate new transaction.

### 3.3. Post-commit, asynchronous, and separate-transaction listener

~~~java
@Component
public class LoyaltyListener {

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        loyaltyService.creditIfAbsent(event.eventId(), event.orderId());
    }
}
~~~

`@ApplicationModuleListener` in Spring Modulith is a shortcut for a listener that receives events after commit and executes asynchronously in a new transaction. When Spring's async infrastructure is enabled, the task is handed to an executor following `@Async` rules.

**Note:** the event itself is still published inside the Spring application; the annotation does not create a message broker, a durable queue, or an end-to-end exactly-once guarantee.

## 4. Enabling `@Async` execution with `@EnableAsync`

A basic configuration can declare:

~~~java
package com.acme.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
public class AsyncConfiguration {
}
~~~

`@EnableAsync` enables Spring's mechanism for processing methods annotated with `@Async`. In applications using proxy-based AOP (the usual default), only calls passing through the Spring proxy are intercepted and handed off to the executor. Calling an async method via `this.on(...)` within the same bean or instantiating with `new` bypasses the proxy and may run synchronously.

Do not assume that just because a class has `@Async` or `@ApplicationModuleListener`, the executor is running as intended. Verify that:

1. The listener bean is Spring-managed and discovered in the `ApplicationContext`.
2. Asynchronous method execution is enabled in an appropriate configuration.
3. The listener method can be intercepted by the AOP proxy/interceptor according to your Spring version and usage.
4. The target executor exists and has capacity to process tasks.
5. Transactional events are published when an appropriate transaction exists and that transaction actually commits.

If no transaction is active at publish time, `@TransactionalEventListener` does not process the event by default unless `fallbackExecution` is intentionally enabled. That is a **transaction phase** issue, not an executor issue.

## 5. Which executor does Spring pick for `@Async`?

When an `@Async` method does not specify an executor name, Spring uses its default executor selection mechanism for asynchronous method execution. Several configuration sources can influence this:

- `AsyncConfigurer#getAsyncExecutor()` if the application defines an `AsyncConfigurer`.
- A matching `TaskExecutor` bean or an executor bean following Spring's naming/resolution rules.
- Spring Boot may auto-configure an `AsyncTaskExecutor` for the application when auto-configuration conditions are met.
- If no suitable executor is found, fallback behavior depending on configuration and Spring version may use a simple executor rather than the bounded pool you expected.

**Do not rely on default bean names by guessing.** Spring Boot may provide an `applicationTaskExecutor` bean, and executor selection can change when the application declares its own `Executor`, `TaskExecutor`, or `AsyncConfigurer`. When multiple executors exist, explicitly determine which executor runs event listeners to avoid contention with web tasks, scheduled jobs, or other async workloads.

Spring lets you specify an executor by name via `@Async("moduleEventsExecutor")`. This is the clearest and most verifiable way when you need a **dedicated pool** for a category of listeners.

### Inspecting the current configuration

With Spring Boot, you can inspect existing `Executor`/`TaskExecutor` beans in the context and verify `@EnableAsync` configuration. To confirm a method runs on the intended executor, set a distinctive `threadNamePrefix` and observe thread names in logs/tests alongside executor metrics.

Do not design your entire program logic around `Thread.currentThread().getName()`; thread names are an observability signal, not a contract guaranteeing ordering or transactions.

## 6. Configuring a dedicated `ThreadPoolTaskExecutor` for listeners

A sample configuration:

~~~java
package com.acme.shop.config;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class EventExecutorConfiguration {

    @Bean(name = "moduleEventsExecutor")
    public ThreadPoolTaskExecutor moduleEventsExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setKeepAliveSeconds(60);
        executor.setThreadNamePrefix("module-events-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);

        return executor; // Spring manages bean initialization and shutdown.
    }
}
~~~

The values `4`, `8`, `200`, and `30` **are only discussion examples**, not a standard configuration for every application.

| Property | Meaning | Trade-offs |
| --- | --- | --- |
| `corePoolSize` | Number of core workers maintained per pool rules | Too low increases wait times; too high wastes threads and resources |
| `maxPoolSize` | Upper bound on workers when the pool scales up | Too high can pressure CPU/DB and external systems |
| `queueCapacity` | Number of tasks that can wait in the queue | Too large hides backlogs and retains many objects in RAM |
| `keepAliveSeconds` | Time excess workers stay alive | Affects how quickly the pool shrinks after a burst |
| `threadNamePrefix` | Identifies threads in logs/traces | Aids observability only; does not ensure business correctness |
| `RejectedExecutionHandler` | Behavior when pool and queue are full | May reject, run on caller, or drop tasks; poor choice easily loses work |
| `waitForTasksToCompleteOnShutdown` | Controls handling of accepted tasks on bean shutdown | Waiting too long delays shutdown; stopping early requires recovery |
| `awaitTerminationSeconds` | Max time shutdown waits for executor termination | Must balance graceful shutdown against deployment platform deadlines |

In `ThreadPoolTaskExecutor`, an important detail is that **the pool typically prefers queuing tasks once core threads are busy; it only grows workers beyond core size when the queue reaches capacity**. Thus, setting `maxPoolSize=64` with a huge queue does not mean a burst of events will immediately run 64 tasks in parallel. Designing properly requires understanding **core + queue + max** together.

## 7. Binding a listener to a dedicated executor while keeping after-commit

When a **named executor** is needed, you can explicitly declare the trio of annotations instead of the shortcut:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderPaid;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderPaidNotificationListener {

    private final NotificationService notifications;

    public OrderPaidNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @Async("moduleEventsExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void on(OrderPaid event) {
        notifications.scheduleIfAbsent(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

This snippet assumes `OrderPaid` is a public event contract and `NotificationService.scheduleIfAbsent` is implemented idempotently. Making the class/method public keeps proxy/AOP behavior transparent when combining `@Async` and `@Transactional`.

For comparison:

~~~java
// Uses the default executor selected for @Async:
@ApplicationModuleListener
public void on(OrderPaid event) {
    notifications.scheduleIfAbsent(event.eventId(), event.orderId());
}
~~~

`@ApplicationModuleListener` is a shortcut that includes `@Async` without exposing an executor-qualifier parameter in the annotation API. If a method needs a separate named executor, the clear option is to **explicitly declare `@Async("moduleEventsExecutor")` alongside the transactional listener and new transaction** as in the previous example, rather than assuming the shortcut accepts an executor name parameter.

Another option is configuring `AsyncConfigurer#getAsyncExecutor()` to change the default executor for unqualified `@Async` methods. However, that is an **application-wide** decision: other `@Async` tasks will be affected as well.

### Do not arbitrarily place `@Async` on the event publisher

~~~java
// Avoid altering semantics just to "look async."
@Async("moduleEventsExecutor")
@Transactional
public void confirmOrder(UUID orderId) {
    // Orders transaction now runs on a different thread.
}
~~~

Moving the **publisher use case** onto an executor changes when the result returns and alters the core business transaction. If the goal is merely to move Notifications work to the background after the order commits, apply async on the **listener** in the right phase, rather than blindly moving the core business flow.

## 8. Sizing the executor by workload, not arbitrary event counts

No single fixed thread-pool size fits every event listener. You need to identify the workload profile.

| Listener workload | Characteristics | Sizing guidance |
| --- | --- | --- |
| CPU-bound, e.g., heavy report calculation | Workers constantly consume CPU | Thread count near CPU capacity; measure CPU saturation |
| DB-bound, e.g., persisting notification jobs | Waits on database, consumes connections | Cap concurrency by DB connection pool and DB capacity |
| HTTP/I/O-bound, e.g., calling external APIs | Heavy network waiting | May need higher concurrency, while respecting rate limits |
| Many short tasks | High frequency, low latency | Measure scheduling overhead and queue wait time |
| Multi-minute tasks | Holds workers long, grows backlog | Consider durable jobs/queues or splitting into smaller steps |

You can roughly estimate average concurrent tasks using:

\[
\text{Concurrent tasks} \approx \text{arrival rate (events/s)} \times \text{average processing time (s)}
\]

For example, with 50 events/second and 0.2 seconds average per event, average concurrency is about 10 tasks, **before accounting for peaks, retries, and latency variance**. This is a load estimation aid, not a direct formula for setting `maxPoolSize`.

You must also bound by downstream dependencies: a 50-thread executor does not help if the database only has 10 available connections and each task holds one connection. Excessive concurrency increases latency and timeouts, triggering retries and creating an overload spiral.

### 8.1. Shared executor or dedicated executor?

A single shared pool is convenient when task counts are small and load is steady. However, if Notifications hits a wave of slow requests, it can saturate the pool and starve Inventory or Loyalty listeners.

Consider splitting executors when:

- Listener groups have different SLAs or priorities.
- One consumer calls slow external APIs while another mainly writes to the DB.
- You want per-domain concurrency limits and backpressure.
- You need overload fault isolation and separate metrics.

In exchange, multiple pools increase total thread count and operational overhead. Track **total concurrency across all pools**, not just each pool in isolation.

## 9. Queues and backpressure when events arrive faster than processing

Suppose the publisher emits 1,000 `OrderPaid` events in a few seconds while Notifications processes 100 events/second. The executor will build up a backlog.

~~~mermaid
flowchart LR
    P["Publisher / commit"] --> Q["Bounded executor queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker N"]
    W1 --> DB[("Notifications DB")]
    W2 --> DB
    W3 --> DB
~~~

A large queue absorbs short bursts, but can delay events for a long time. An unbounded queue retains many event objects in RAM and hides problems until out-of-memory errors hit. A smaller queue forces the system to handle **rejection** sooner.

### 9.1. Policies when the pool is full

| Policy | Behavior | Risk for event listeners |
| --- | --- | --- |
| `AbortPolicy` | Rejects the task with an exception | Requires observability and publication recovery; listener must not be treated as succeeded |
| `CallerRunsPolicy` | If not shut down, runs the task on the submitting thread | "Async" can collapse onto the publisher/after-commit thread and spike latency |
| `DiscardPolicy` | Drops the rejected task without throwing an exception | Very dangerous for business workflows because tasks vanish silently |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries submitting the new one | Can silently lose previously scheduled work without clear signals |
| Custom handler | Can record metrics, throttle, or reject in a controlled way | Must carefully design retry/recovery without blocking indefinitely |

For event flows requiring reliability, prioritize **detectable overload**, durable publication storage, and explicit recovery/retries instead of silently dropping tasks. `AbortPolicy` makes failures visible, yet **a rejection exception by itself does not guarantee the event is automatically resent**; verify your configured publication registry and resubmission mechanisms.

### 9.2. Backpressure needs durable storage

An in-memory executor queue **is not a durable queue**: when the JVM stops, tasks waiting in RAM can be lost. If the system must guarantee no post-commit events are dropped, configure an appropriate publication registry/outbox/durable queue and define how incomplete publications are redelivered.

In Spring Modulith, the **Event Publication Registry** can persist publications for transactional listeners and support tracking and recovery when listeners fail to complete. Enabling the registry does not automatically configure infinite retries, retry backoff, or exactly-once processing in the consumer.

## 10. Where does the transaction actually live?

A recommended workflow:

~~~mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as Orders
    participant DB as Orders DB
    participant R as Registry
    participant E as Async Executor
    participant N as Notifications
    Client->>O: confirmPayment(orderId)
    O->>DB: Update Order = PAID in Orders TX
    O->>R: publish OrderPaid / record publication if configured
    O->>DB: COMMIT
    R-->>E: AFTER_COMMIT - submit task
    E-->>N: on(OrderPaid) on worker thread
    N->>N: Transaction REQUIRES_NEW
    N->>N: Commit notification job
    N-->>R: Publication completed per registry mechanism
~~~

Cases to distinguish:

- **Publisher rolls back:** the `AFTER_COMMIT` listener does not process a committed change.
- **Publisher commits, then listener fails:** the Orders transaction remains committed; the listener's transaction can roll back independently.
- **Publisher commits, executor has not run yet:** Orders already has the new state while Notifications has not yet created its state—eventual consistency.
- **Listener finishes, then system fails before marking completion:** the same event may be redelivered; the consumer must be idempotent.
- **Executor rejects immediately on submit:** error handling and publication recovery are required; never assume the task was queued.

`REQUIRES_NEW` creates a new consumer transaction when the method is intercepted by the transactional infrastructure; it does not mean the listener automatically writes to a separate database or shares a distributed transaction with the publisher.

### Do not hold the publisher's transaction on a worker

Spring's thread-local transaction context does not automatically propagate to an `@Async` worker. That is why the consumer must open its own transaction when performing writes. Do not pass the publisher's `EntityManager`, lazy-proxied JPA entities, or JDBC connections into an event for use on another thread.

Events should carry immutable values such as `eventId`, `orderId`, `occurredAt`, and any necessary business snapshot.

## 11. Listener error handling and the Event Publication Registry

When an `@Async` method returning `void` throws an exception, the original caller usually does not receive that exception as a synchronous result. Spring provides `AsyncUncaughtExceptionHandler` to log or handle uncaught exceptions from void async methods. Yet **logging an exception is not enough** to ensure a publication is retried.

In Spring Modulith, pairing transactional event listeners with an appropriate **Event Publication Registry** helps track incomplete publications. You must set up the publication storage backend, choose a resubmission/republication mechanism, and define operational policies matching your **actual library version**.

An idempotent example in the Notifications module:

~~~java
@Service
public class NotificationService {

    private final NotificationJobRepository jobs;

    public NotificationService(NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    public void scheduleIfAbsent(UUID eventId, UUID orderId) {
        // Business pseudocode: backed by a DB unique constraint.
        if (jobs.existsBySourceEventId(eventId)) {
            return;
        }

        jobs.save(NotificationJob.forOrderPaid(eventId, orderId));
    }
}
~~~

This snippet illustrates the API shape; `NotificationJob` and `NotificationJobRepository` must be implemented. **Checking exists-then-insert in Java alone is not race-safe**: define a unique constraint on `source_event_id` or the appropriate business key, and handle unique violations properly. Recording that the event was processed and updating state must occur inside the consumer's transaction.

### Why is idempotency needed even with a single-thread pool?

Setting `corePoolSize=1` does not prevent an event from being redelivered after an application restart, nor does it stop two JVMs from processing the same business key via different paths. The "already processed" state must be durable outside RAM; keeping a `Set<UUID>` in a singleton listener lives only in local memory and vanishes on restart.

For external side effects such as sending emails or calling shipping APIs, a database transaction also cannot undo actions already taken externally. Use a durable job/outbox, partner-supported idempotency keys, or proper reconciliation and compensation processes.

## 12. `TaskDecorator`, logging, and context propagation

When switching to an executor thread, values stored in the request thread's `ThreadLocal` **do not propagate automatically**. For example:

- Logging MDC and correlation IDs.
- Micrometer observation/tracing context.
- Security context or tenant context stored in thread locals.
- HTTP-bound request attributes.

Losing context makes logs hard to trace or causes errors when a listener expects current-request data.

Spring supports `TaskDecorator` on `ThreadPoolTaskExecutor` to wrap tasks and copy a **selected set of context values** onto the worker thread. If the application uses Micrometer Context Propagation, consider `ContextPropagatingTaskDecorator` depending on your dependencies and Spring version.

**Distinguish two kinds of data:**

| Data | Appropriate handling |
| --- | --- |
| `eventId`, `orderId`, durable business metadata | Put in the event contract or persist alongside the publication |
| Trace/correlation for observability | Appropriate context propagation/decorator |
| HTTP request object, JPA session, database transaction | Do not pass for use in an async listener |
| Access tokens/session secrets | Do not put in events; resolve permissions and identity via security policy |
| Tenant/business identity needed for long-lived work | Represent explicitly as storable data, not solely in ThreadLocal |

Note: an event may be reprocessed **after an application restart**. At that point, the original request thread's context no longer exists, even if a `TaskDecorator` was initially used. Information essential for reprocessing must be durably stored in the event or corresponding record.

## 13. Do virtual threads replace `ThreadPoolTaskExecutor`?

With Java 21+ and an appropriate Spring Boot configuration, an application can use virtual threads for certain asynchronous tasks; Spring Boot offers `spring.threads.virtual.enabled=true` where supported.

Virtual threads reduce the overhead of many I/O-waiting threads in suitable scenarios. However:

- They **do not increase database connection counts** and do not bypass external API rate limits.
- Thousands of concurrent tasks can still overload dependent services.
- They do not automatically guarantee durable publications, ordering, transactions, or retries.
- Blocking libraries, `synchronized` blocks, or native resources can affect performance; benchmark with realistic workloads.
- Concurrency limiting and backpressure are still needed at an appropriate layer, even when tasks run on virtual threads.

Therefore, choosing a platform-thread pool or a virtual-thread executor is an **execution decision**, separate from event contracts and business correctness. Do not use virtual threads as an excuse to skip queue metrics, timeouts, or idempotency.

## 14. Shutdown and restart: what happens to pending tasks?

During rolling deployments or server shutdowns, an executor may still hold queued or in-flight tasks.

### 14.1. Graceful shutdown

`ThreadPoolTaskExecutor` provides options to wait for accepted tasks to finish when the application shuts down. Choose a wait duration within Kubernetes/systemd or deployment infrastructure shutdown limits; if the platform deadline is shorter than the listener needs, tasks can still be interrupted.

Do not extend shutdown indefinitely because of an HTTP call without a timeout. Every listener needs explicit DB/API timeouts, optionally paired with circuit breakers or rate limits.

### 14.2. Publication recovery

If the process terminates unexpectedly, the in-memory queue is lost. When using an Event Publication Registry with a suitable persistence backend, incomplete publications can be recovered via the configured resubmission mechanism.

To properly evaluate reliability, test crash points:

1. After Orders commits, before the executor runs.
2. While the task is sitting in the queue.
3. After the listener starts its transaction, before it commits.
4. After consumer state commits, before the publication is marked complete.

In every case, the goal is correct final state, observable publication status, and no duplicated side effects.

## 15. Testing the executor and listeners

A solid test suite must prove both **correct wiring** and **correct business semantics**. Checking that a class has `@Async` is not enough.

### 15.1. Testing wiring

Verify:

- The `moduleEventsExecutor` bean exists with the expected name and type.
- `@EnableAsync` is active.
- The listener is registered once by Spring as intended.
- The listener method specifies `@Async("moduleEventsExecutor")` when a dedicated pool is required.
- Thread names in logs/traces match `module-events-` (only as a wiring verification aid).

If two beans with the same listener role are accidentally registered, a single event can spawn two tasks. A proper executor does not prevent duplicate listener definitions.

### 15.2. Testing post-commit transactions

An integration-test sketch using `TransactionTemplate`, `ApplicationEventPublisher`, and the outcome repository:

~~~java
@SpringBootTest
class OrderPaidListenerIntegrationTest {

    @Autowired TransactionTemplate transactions;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired NotificationJobRepository jobs;

    @Test
    void listenerCreatesJobAfterCommit() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        transactions.executeWithoutResult(tx -> {
            publisher.publishEvent(
                    new OrderPaid(eventId, orderId, Instant.now())
            );
        }); // Transaction has committed after the callback finishes.

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(jobs.existsBySourceEventId(eventId)).isTrue()
        );
    }
}
~~~

This example assumes `OrderPaid` is defined with the matching constructor, Spring/JUnit/Awaitility/AssertJ imports are present, and the test setup provides transactions. It is a **test sketch**; DTOs, wiring, and database setup may need adjustment for your project.

Use `await()` with a timeout to wait for the final outcome. Do not use `Thread.sleep(1000)` and assume the listener always finishes within one second. Avoid wrapping the entire test in a default-rollback transaction, as `AFTER_COMMIT` listeners may not fire.

### 15.3. Testing overload and error handling

| Scenario | What to verify |
| --- | --- |
| 10 events published in committed transactions | All work is processed; no jobs lost |
| Queue fills up | Rejections are detected and measured, and publications have recovery |
| Listener fails transiently | Listener transaction rolls back; incomplete publication can be reprocessed |
| Two events share a business key | Unique constraint/idempotency protects state |
| Event redelivered after restart | Side effects are not duplicated |
| Executor shuts down with queued tasks | No unrecoverable work lost; shutdown policy works as designed |
| Stale event arrives after a newer version | Consumer does not overwrite newer state out of order |
| Missing MDC/trace on executor thread | Propagation and correlation logs match design |

You do not always need unit tests simulating thousands of events; throughput and backpressure tests belong at the integration or load-test level with realistic pools and databases.

### 15.4. Spring Modulith test support

Spring Modulith provides `@ApplicationModuleTest` and the `Scenario` API to verify publications and asynchronous conditions. In module-slice tests, ensure the expected listener and executor beans are bootstrapped; if a slice test strips out needed configuration, results will not reflect production.

Combine this with architectural verification:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Architecture tests verify Spring Modulith-supported dependencies; they **do not replace** tests for thread pools, transactions, and retries.

## 16. Observing executors and publications

To know whether async listeners are keeping up, measure from event publication to consumer completion.

| Metric group | Signals to observe | Meaning |
| --- | --- | --- |
| Executor | `activeThreads`, `poolSize`, `queueDepth` | Overloaded or still has headroom |
| Timing | Queue wait, processing duration, end-to-end latency | Whether delay comes from queue, DB, or API |
| Outcomes | Completed, failed, rejected task counts | Detecting failures and saturation |
| Publication registry | Pending/incomplete publications, oldest age, retries | Which events have not finished processing |
| Database / API | Connection wait, timeouts, rate-limit errors | Whether executor exceeds dependency capacity |
| Tracing | `eventId`, `eventType`, `orderId`, `listenerName` | Correlating execution attempts and retries |

Micrometer/Actuator can expose metrics for executors and async tasks depending on instrumentation and Spring Boot version. Do not assume every metric exists out of the box in all setups; verify actual metrics endpoints.

Example structured log:

~~~text
event=OrderPaid eventId=E1 listener=NotificationListener thread=module-events-3 phase=STARTED
event=OrderPaid eventId=E1 listener=NotificationListener thread=module-events-3 phase=COMPLETED
event=OrderPaid eventId=E2 listener=LoyaltyListener thread=module-events-5 phase=FAILED reason=DB_TIMEOUT
~~~

Do not log entire events containing sensitive data. IDs should suffice for tracing without exposing secrets, tokens, or payment details.

**Warning signs:** continuously growing `queueDepth`, rising age of oldest pending publications, increasing rejection rates, or end-to-end latency breaching SLAs. Increasing `maxPoolSize` is only one lever; if the DB is already saturated, adding threads can worsen errors.

## 17. Common mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Assuming `@TransactionalEventListener` is automatically async | Callback can still tie up the publisher thread after commit | Enable async and choose an executor when needed |
| Adding `@Async` to `@EventListener` without checking commit | Consumer runs before source state commits | Use `AFTER_COMMIT` transactional listener |
| Forgetting `@EnableAsync` | Async interceptor may never activate | Check configuration and proxy wiring |
| Using the default executor blindly | Workloads contend for the same pool | Name the executor explicitly and observe at runtime |
| Unbounded queue | Huge backlogs, high RAM, unpredictable latency | Use bounded queues and backpressure |
| Assuming `CallerRunsPolicy` is always async | Tasks can run on the submitting thread | Pick rejection policy deliberately |
| `DiscardPolicy` for business events | Work silently lost | Use fail-visible handling + durable recovery |
| Increasing threads without checking DB pool | Timeouts, lock contention, retry storms | Measure dependency capacity before sizing |
| Passing `EntityManager`/HTTP request in events | Wrong thread/lifecycle and closed context | Pass immutable business data |
| Relying on an in-memory queue for durability | Tasks lost on JVM crash | Use an appropriate publication registry/outbox |
| Catching exceptions without reporting failure | Registry may mark completion falsely | Let errors be recorded or update failure state properly |
| Using a singleton `Set` of processed IDs | Dedup lost on restart, diverges across replicas | DB unique constraints/idempotency |
| Testing state immediately after publish | Flaky tests because async has not run yet | Await final condition with timeout |

## 18. Hands-on exercises

### Exercise 1 — Choose executors for listener groups

A system has three listeners:

- Notifications calls an email API, averaging 150 ms, with a rate limit.
- Reporting runs CPU calculations of ~20 ms/event.
- Inventory writes to the DB taking ~50 ms/event, with a bounded DB connection pool.

Decide whether to share or split pools, choose initial concurrency limits, and list the metrics to observe before tuning.

### Exercise 2 — Analyze mistimed code

~~~java
@Async("moduleEventsExecutor")
@EventListener
public void on(OrderPaid event) {
    emailClient.sendPaidEmail(event.orderId());
}
~~~

Explain why this listener could send an email before the publisher's transaction commits, and propose the right annotation combination to run **after commit** in a separate transaction.

### Exercise 3 — Simulate rejection

Configure a pool with 1 core thread, max 2 threads, queue capacity 2, and `AbortPolicy`. Publish a burst of events whose listener waits on I/O. Observe when the queue fills, tasks are rejected, and how publication recovery behaves in your setup. Try switching to `CallerRunsPolicy` and compare publisher request latency.

### Exercise 4 — Handle duplicates

Create a scenario where the listener commits a job but the application crashes before the publication completes. After restart, the publication is redelivered. Design a table with a unique `source_event_id` and test that only one job is created.

### Exercise 5 — Track threads and tracing

Attach `threadNamePrefix="module-events-"` and a correlation ID to logs. Use `TaskDecorator` or an appropriate context-propagation mechanism to trace across threads. Verify that a publication retried after restart still carries the required event ID even though the original request thread is gone.

## 19. Production readiness checklist for listener executors

- [ ] Clear distinction between synchronous, post-commit, and executor-thread listeners.
- [ ] `@EnableAsync` and Spring proxies/interceptors verified working.
- [ ] Actual executor for every listener identified rather than guessing default names.
- [ ] Pool and queue sized for throughput, latency, DB connections, and API rate limits.
- [ ] Rejection policy chosen intentionally, never silently dropping business tasks.
- [ ] Bounded queues and backpressure configured to prevent unbounded RAM backlogs.
- [ ] Listeners persisting state run in their own separate transaction after commit.
- [ ] Suitable publication registry/outbox backend and failure retry/republication mechanism configured.
- [ ] Listeners are idempotent when receiving the same event multiple times.
- [ ] No JPA entities, transactions, or request/session objects passed to async threads.
- [ ] Context propagation policy established for logs/traces alongside durable business metadata.
- [ ] Tested for rollbacks, overload, rejections, restarts, and duplicate delivery.
- [ ] Shutdown timeouts, executor metrics, and publication backlog alerts configured.

## 20. Key Takeaways

**An executor is an execution resource for listeners, not a guarantee of event durability.** In Spring Modulith, `@ApplicationModuleListener` helps receiving modules run post-commit, asynchronously, and in a new transaction. When a dedicated named executor is needed for specific listeners, combine `@Async("moduleEventsExecutor")` with `@TransactionalEventListener(AFTER_COMMIT)` and `@Transactional(REQUIRES_NEW)` for exact control.

Thread pools and queues heavily influence throughput, wait times, and overload resilience. Proper configuration derives from business needs, workload characteristics, and DB/API limits, paired with explicit rejection policies. When the application stops or a listener fails, a properly configured publication registry/outbox and retry mechanism are what allow tracking and recovering unfinished work. Consumers must remain idempotent because events can be redelivered.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — `@ApplicationModuleListener`, transactions, and Event Publication Registry.
- [Spring Modulith — ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html) — annotation composition.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html) — `@EnableAsync`, `@Async`, executor qualification, and exception handling.
- [Spring Boot — Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html) — auto-configuration, thread pools, and virtual threads.

> Thread/queue numbers and code snippets are learning examples. Before deploying to production, verify APIs, bean selection, and lifecycle behavior against your exact Spring Framework, Spring Boot, and Spring Modulith versions.
