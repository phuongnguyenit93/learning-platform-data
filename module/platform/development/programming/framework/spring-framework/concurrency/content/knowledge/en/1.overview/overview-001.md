# Concurrency in Spring: Purpose and Use Cases

An API may work correctly with a single user yet become slow or return wrong results when multiple requests arrive at the same time. An email-sending task can hold an HTTP handling thread for too long. A data-synchronization schedule can contend for database connections with customer-facing request threads. These are all problems of how multiple units of work make progress together and share resources.

In the `SPRING_CONCURRENCY` module, concurrency is approached through `TaskExecutor`, `@Async`, `CompletableFuture`, task scheduling, and virtual threads integration. The goal is to choose the right way to organize work while controlling task counts, waiting times, bean state, context, and errors. This opening lesson helps determine when to use those tools before diving into detailed configuration.

After this lesson, you should be able to explain:

- How concurrency, parallelism, and asynchronous execution differ.
- Whether a business requirement needs an immediate result, background execution, or scheduled execution.
- Which Spring component fits each need.
- Why adding threads can make a system slower or corrupt data if limits are missing.

## 1. Concurrency, Parallelism, and Asynchronous Execution

**Concurrency** is when multiple units of work have overlapping lifecycles and share opportunities to make progress. They do not all have to run on the CPU at the exact same instant. A thread waiting on a network response can yield processing resources to another task.

**Parallelism** is when multiple computations actually execute at the same instant, typically across multiple CPU cores. Parallelism depends on hardware, CPU limits, and how independent the pieces of work are.

**Asynchronous execution** describes the relationship between a caller and the delegated work: the caller does not have to wait for the work to finish immediately at that call site. The result may be received later via a future, callback, or another notification mechanism.

| Concept | Core Question | Example |
| --- | --- | --- |
| Concurrency | Which tasks exist and make progress together? | Multiple checkout requests accessing the service at once |
| Parallelism | Which computations actually run at the exact same time? | Two image-processing parts running on two CPU cores |
| Asynchronous execution | Does the caller have to wait for immediate completion? | Submitting a report generation request and receiving a job ID |

These three concepts can appear together, yet they are not synonymous. A call returning a `CompletableFuture` may already have its result ready, so that return type alone does not prove a new thread was created. A task offloaded to a worker may still use a blocking HTTP client and block on the network inside the worker. Moving where waiting happens does not turn a blocking library into a non-blocking one.

Concurrency also already exists in many Spring applications before developers add `@Async`: HTTP servers routinely handle multiple requests concurrently, listeners receive multiple messages, and scheduled jobs can run at the same time as requests. Therefore, avoiding async annotations does not eliminate shared-data issues.

## 2. What Does Concurrency Aim to Improve?

### Reducing the Waiting Time of a Request

Suppose an overview screen needs customer information from service A taking around 180 ms and purchase history from service B taking around 260 ms. If the two queries are independent:

```text
Sequential:  A ── 180 ms ──> B ── 260 ms ──> combine results
Concurrent:  A ── 180 ms ──┐
             B ── 260 ms ──┴──> combine results
```

Without queueing, the time for the two branches can approach the slower branch rather than the sum of both. These numbers illustrate how to reason about timing, not a performance guarantee: there is still overhead from task submission, result combination, networking, and resource contention.

If query B requires an ID just produced by A, the dependency order must be preserved. Trying to run both steps concurrently will break business logic or force complex waiting mechanisms without delivering the intended benefit.

### Keeping User-Facing Threads Focused on Essential Work

Generating a large report can take tens of seconds. Instead of forcing the user to hold an HTTP connection open until completion, the system can accept the request, create a job record, and return an ID for status lookup.

Distinguish three business milestones: **request accepted**, **execution started**, and **completed**. Returning HTTP 202 only indicates that the request was accepted for processing; it must not be presented as if the report was already generated successfully. A design can use states such as `PENDING`, `RUNNING`, `SUCCEEDED`, and `FAILED` for user tracking.

### Increasing Service Capacity When Most Time Is Spent Waiting on I/O

A task making network calls or database queries may spend far more time waiting than computing. Allowing independent tasks to progress together makes productive use of that wait time. However, if all tasks pile onto an already saturated database, adding concurrency only builds a longer queue.

For CPU-heavy tasks such as compression or image processing, CPU capacity is the primary limit. Splitting work and running it in parallel only helps when chunks are large enough, sufficiently independent, and coordination cost is reasonable. Creating far more threads than available CPU capacity does not manufacture extra compute power.

### Proactively Triggering Work on a Schedule

Reconciliation, data synchronization, and expired-data cleanup require a time-based trigger. This problem differs from offloading a call from a request-handling thread, even though once running these jobs still share CPU, memory, connections, and beans with the rest of the application.

## 3. Where Do the Tools Live in Spring?

| Component | Role | Key Point to Remember |
| --- | --- | --- |
| `TaskExecutor` | Accepts a task for execution according to a configured strategy | It is an abstraction; not every implementation runs asynchronously |
| `ThreadPoolTaskExecutor` | Manages execution using a configurable thread pool | Must choose worker counts, queue capacity, and a rejection policy |
| `@Async` | Declares that a bean method should execute via an executor | Needs async support enabled and a call through the Spring proxy in default mode |
| `CompletableFuture` | Represents a result that will complete and composes processing steps | It is a Java API; execution behavior depends on how stages and executors are specified |
| `TaskScheduler`, `@Scheduled` | Triggers work at a point in time or on a recurring schedule | Scheduling does not replace business state management |
| Virtual threads | A lightweight JVM thread execution option | Worth considering for many I/O-waiting tasks; resources outside the JVM remain finite |

Spring provides two separate abstractions for task execution and scheduling: `TaskExecutor` and `TaskScheduler`. With `@Async`'s default proxy mode, an internal call such as `this.doWork()` bypasses the proxy and therefore is not dispatched asynchronously by that annotation. Extracting the target method into another bean is the standard way to establish the call boundary. See the [Spring Task Execution and Scheduling documentation](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

Do not treat `@Async` as a durable queue platform. Tasks held only in process memory can be lost if the process stops abruptly. If requirements include surviving restarts, controlled retries, and history lookup, design persistent state storage, a durable queue, or an appropriate job-processing infrastructure.

## 4. Common Use Cases

### 4.1. Aggregating Data from Multiple Independent Services

A product detail page fetches price, inventory, and reviews. Independent queries can be launched and their results combined. Before implementing, decide:

- Which fields are mandatory, and which may be omitted or served from stale data.
- What the overall request deadline and each client timeout are.
- Whether one branch failing fails the whole response or yields a partial response with missing data.
- How many concurrent calls are permitted to each downstream service.

Do not blindly replace an inventory lookup error with `0`: users may interpret that as "out of stock" when the system simply failed to query inventory. Fallbacks must carry clear business meaning.

### 4.2. Performing Follow-Up Work After a Primary Operation

After an order is recorded, the system may send an email or update a secondary report. Separating that step reduces response latency if business rules allow eventual completion.

However, dispatching the task before the order-creation transaction commits can cause the worker to miss the order or send a notification for an order that later rolls back. You must trigger the work after commit. If losing the event when the process stops between commit and dispatch is unacceptable, a durable mechanism such as a transactional outbox is required; a standalone `@Async` call does not close that gap.

### 4.3. Bounded Batch Processing

Importing a customer list, generating invoices, or converting many files can be split into units of work. The unit size should be small enough to track failures yet not so tiny that scheduling overhead dominates execution time.

Never submit hundreds of thousands of tasks to an executor in an unbounded loop. A large import can exhaust all memory or starve live online requests. Batching, bounding in-flight work, persisting progress, and isolating resource budgets for background work help prevent this.

### 4.4. Scheduled Synchronization or Cleanup

A job that should run after the previous run finishes may fit fixed delay; a job tied to times of day may fit cron. Choose the schedule from business requirements rather than whichever annotation attribute is easiest to write.

Ask further: what if a run lasts longer than the expected interval, how are failures of a prior run handled, and are multiple application instances running? An annotation on each instance does not grant cluster-wide exclusive execution. When only one instance may execute, appropriate coordination or distributed locking is needed; operations should also be safe to rerun.

### 4.5. Serving Many Blocking Calls with Virtual Threads

Virtual threads can increase concurrency capacity when many tasks spend most of their time waiting on I/O while keeping sequential code style. They do not make CPU-bound computations run faster. See the [Java 21 Virtual Threads guide](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html).

In Spring Boot versions with appropriate support, virtual threads require Java 21 or higher and can be enabled with `spring.threads.virtual.enabled=true`. Auto-configured executors also depend on executor beans already declared by the application. Always verify the actual configuration of your version instead of assuming every pool and scheduler switched to virtual threads. See [Spring Boot Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html).

Even with huge numbers of virtual threads, a database may still allow only a few dozen connections and a partner service still enforces quotas. You must bound concurrent operations using those resources; changing the thread type does not replace overload control.

## 5. Example: Fetching Two Data Sources for an Overview Screen

Suppose customer information and purchase history are two independent data sources. The example below illustrates the boundary between executor configuration, I/O work, and result combination. Each class lives in its own file under a Spring-scanned package; `package` declarations are omitted for brevity. The `record` syntax requires Java 16 or higher.

### Step 1: Declare a Bounded Executor

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {
    @Bean("lookupExecutor")
    public ThreadPoolTaskExecutor lookupExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("lookup-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

The values 4, 8, and 20 are purely illustrative and must be tuned based on load and downstream limits. When core workers are busy, tasks are queued; when the queue is full, the pool can grow up to the maximum size. If no more tasks can be accepted, this policy rejects the task. `ThreadPoolTaskExecutor` can throw `TaskRejectedException`; the caller submitting work must handle that case. Spring manages the lifecycle of executors declared via `@Bean`. See the [ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html).

### Step 2: Place I/O Calls in a Separate Bean

Assume the application already provides two beans, `CustomerClient` and `OrderClient`. Each exposes `fetch(long customerId)` returning `String`, backed by an HTTP client or data-access layer with configured timeouts. These are integration points to supply in a real application; this snippet is not a standalone runnable project.

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class DashboardLookups {
    private final CustomerClient customerClient;
    private final OrderClient orderClient;

    public DashboardLookups(CustomerClient customerClient,
                            OrderClient orderClient) {
        this.customerClient = customerClient;
        this.orderClient = orderClient;
    }

    @Async("lookupExecutor")
    public CompletableFuture<String> customer(long customerId) {
        String customer = customerClient.fetch(customerId);
        return CompletableFuture.completedFuture(customer);
    }

    @Async("lookupExecutor")
    public CompletableFuture<String> orders(long customerId) {
        String orders = orderClient.fetch(customerId);
        return CompletableFuture.completedFuture(orders);
    }
}
```

Here, `completedFuture(...)` wraps the value after the client has returned inside the worker. The future received by the caller from the proxy tracks the overall asynchronous execution. An `@Async` method can return `void` or a `Future` type, with `CompletableFuture` being convenient for composition. See the [@Async API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/annotation/Async.html).

Shared clients must also support this concurrent access pattern. Never pass an entity attached to a persistence context or a mutable request-scoped state object to a worker and assume it is safe.

### Step 3: Combine Results Without Waiting Sequentially per Branch

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Service;

@Service
public class DashboardService {
    private final DashboardLookups lookups;

    public DashboardService(DashboardLookups lookups) {
        this.lookups = lookups;
    }

    public CompletableFuture<Dashboard> load(long customerId) {
        CompletableFuture<String> customer = lookups.customer(customerId);
        CompletableFuture<String> orders = lookups.orders(customerId);

        return customer.thenCombine(orders, Dashboard::new)
                .orTimeout(800, TimeUnit.MILLISECONDS);
    }

    public record Dashboard(String customer, String orders) {}
}
```

Both calls are dispatched before combining results, giving them a chance to progress concurrently if the executor and downstream sources have capacity. `thenCombine` succeeds only if both inputs succeed; failure in either branch fails the combined result. The calling layer must observe and map that error into an appropriate response rather than ignoring the future.

`orTimeout` limits how long the combined future waits to complete once applied; it does not automatically stop running HTTP or JDBC calls. Per-client timeouts and an overall request deadline remain essential. Methods such as `supplyAsync` without an explicit executor typically use the common pool; `thenCombine` stages without the `Async` suffix do not guarantee execution on a separate pool. See the [Java CompletableFuture API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

If the executor rejects immediately at submission time, the method call may throw before returning a future; a timeout attached to the future does not handle that case. If the first branch was accepted while the second was rejected, the first branch is not automatically cancelled either. This is why both admission limits and per-branch submission failure handling must be designed.

This example still requires two real data sources, client timeouts, and caller-side error handling before being used in a full feature. It demonstrates task organization structure rather than prescribing optimal pool numbers for every application.

## 6. Safety Boundaries to Define Up Front

### Shared State Inside Beans

Spring uses singleton scope by default: one bean definition typically corresponds to one instance per container. Multiple requests or workers can invoke that instance concurrently. This scope does not automatically make mutable fields thread-safe. See [Spring Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html).

The following example is unsafe because per-call information is stored in a shared field:

```java
@Service
public class UnsafeReportService {
    private String currentCustomerId;

    public String build(String customerId) {
        currentCustomerId = customerId;
        return "Report for " + currentCustomerId;
    }
}
```

Another call can overwrite `currentCustomerId` between the assignment and the read. Using parameters and local variables for per-call data removes unnecessary shared state:

```java
public String build(String customerId) {
    String reportOwner = customerId;
    return "Report for " + reportOwner;
}
```

A local variable does not make the referenced object immutable. If multiple threads still hold references to the same mutable `List`, contention remains. For state that must be shared, define atomic operations, use thread-safe structures, or synchronize properly. Invariants such as balances, inventory, or uniqueness often also need protection at the data layer, especially across multiple application instances.

### Context and Transactions Across Thread Boundaries

Do not assume thread-bound data automatically appears on the worker thread. Trace IDs, logging MDC, authentication details, or tenant information must be propagated explicitly and cleared when the worker is reused. Pass only required data and avoid retaining references to the full request beyond its lifecycle.

With imperative transactions managed by `PlatformTransactionManager`, the transaction context is bound to the current thread and does not automatically propagate to a new thread. If a worker needs its own transaction, define its boundary explicitly; that transaction does not automatically become an atomic part of the caller's transaction. See the [@Transactional API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

### Errors, Overload, and Timeouts

Every concurrent design must answer at least four questions:

| Question | Consequence if Ignored |
| --- | --- |
| Who observes errors after the caller has moved on? | Work fails silently without users or operators knowing |
| What happens when workers and queues are full? | Growing backlog or unrecorded task loss |
| After how long is a result no longer useful? | Tasks keep consuming resources for expired requests |
| Is it safe to rerun the same task? | Retries or duplicate submissions can create duplicate invoices, emails, or transactions |

With `@Async` returning `void`, exceptions are not propagated back to the caller through a return value; an observation mechanism such as `AsyncUncaughtExceptionHandler` is required. A `try/catch` wrapping only the outer call site will not catch failures thrown later inside the worker. When retrying, bound attempts, wait intervals, and retryable conditions; avoid having many tasks retry immediately while a downstream service is overloaded. Annotation error handling is described in the [Spring documentation on @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async).

## 7. Choosing an Approach from Business Requirements

| Need | Approach to Consider | Conditions to Verify |
| --- | --- | --- |
| Short operation needing an immediate result | Keep execution simple | Have you measured an actual bottleneck? |
| Multiple independent queries within one response | Executor and future composition | Overall deadline, fan-out limits, per-branch error policy |
| Secondary work allowed to finish later | Background task with observable outcome | Can tasks be lost on restart? Must it run after commit? |
| Long-running work needing tracking and recovery | Persistent state and dedicated job infrastructure | Progress, retries, idempotency, crash recovery |
| Time-triggered execution | Scheduling | Timezone, run duration, multi-instance coordination |
| Very many blocking I/O operations | Consider virtual threads when supported | Connection limits, quotas, memory, actual configuration |
| CPU-heavy computation | Split work and bound parallelism | Available CPU, split/merge overhead, impact on other requests |

Do not size pools solely from desired request throughput. For example, each request spawning three queries exerts very different pressure than one spawning a single query. Trace the entire path: incoming request rate, branches per request, queues, workers, connection pools, and target service capacity.

When evaluating a design, measure tail latency (such as p95/p99), active task counts, queue wait times, rejections, timeouts, and connection usage. Clean averages can hide a subset of users waiting much longer once queues begin building up.

## 8. Self-Check with a Scenario

An e-commerce system performs three actions when a customer confirms an order: saving the order, calling a product-recommendation service, and sending an email. Under higher load, the API becomes slow and occasionally the email reports a nonexistent order.

Analyze using these questions:

1. Which action determines whether the order succeeds, and which ones may fail independently?
2. Does product recommendation truly need to sit on the order-confirmation response path?
3. Is email dispatched before or after the order-saving transaction commits?
4. If the application stops right after commit, where is the email request retained?
5. When the email service is slow, are in-flight tasks and queues bounded?
6. Does the email-sending bean store the current order in a shared field?

A sound design keeps order confirmation inside a clear transaction boundary, decides whether recommendations need waiting or can be skipped under a business policy, and emits the email request from committed data. If the email must still be delivered after a process crash, persist the request durably alongside safe retry handling. Only then select the executor, scheduler, or queue-consumer mechanism that matches the required guarantees.
