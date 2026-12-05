# Scheduling Blocking Infrastructure Calls in a WebFlux Application

## Goals and Context

Spring Cloud Service Broker frequently combines the reactive APIs of Spring WebFlux and Reactor with infrastructure provider SDKs. Some SDKs still rely on blocking I/O: JDBC calls, file reads, querying cloud management libraries, running synchronous commands, or calling legacy HTTP clients. If those APIs are called directly on a Reactor event loop, a single slow operation can hold the thread serving many other requests and degrade the availability of the entire broker.

This lesson explains how to schedule blocking calls onto an appropriate scheduler in a WebFlux application. The goal is to keep the reactive flow non-blocking, bound concurrency, and properly handle timeouts, errors, cancellation, and request context.

After this lesson, you will be able to:

- Identify blocking calls inside a service broker.
- Explain the roles of the event loop, `subscribeOn`, and `publishOn`.
- Wrap a blocking SDK with `Mono` or `Flux` and shift it to the bounded elastic scheduler.
- Create a dedicated scheduler with thread and queue limits when needed.
- Combine reactive APIs with blocking adapters without blocking the event loop.
- Bound concurrency, configure timeouts, and handle retries safely.
- Write tests to detect blocking calls running on the wrong thread.
- Decide when to use a scheduler and when to offload work to a durable worker.

## 1. Why Must WebFlux Avoid Blocking?

WebFlux is built on a non-blocking model. Reactor Netty typically uses a small group of event loops to accept connections, read data, dispatch callbacks, and write responses. A single event loop can serve many requests asynchronously.

If a handler invokes a blocking method, the current thread must wait until I/O finishes. During that time, the event loop cannot process any other callbacks assigned to it.

Unsafe example:

~~~java
public Mono<ServiceInstance> getInstance(String id) {
    ServiceInstance instance = blockingCloudClient.findInstance(id);
    return Mono.just(instance);
}
~~~

`findInstance` is called immediately when `getInstance` executes. If a controller or service invokes it on the event loop, the event loop is blocked before `Mono` is even returned.

A single request might only take a few hundred milliseconds, but when many requests wait on the backend simultaneously, all event loops can become occupied. Users experience rising latency, request timeouts, and falling throughput even when CPU usage is not high.

### 1.1. Common Sources of Blocking

| Source | Example | Handling approach |
|---|---|---|
| JDBC | `JdbcTemplate`, synchronous JPA repositories | Offload JDBC calls to a blocking scheduler or use R2DBC |
| Synchronous HTTP client | `RestTemplate`, blocking Apache client | Use `WebClient` or wrap the client on `boundedElastic` |
| Cloud SDK | Synchronous SDKs managing databases, buckets, networks | Use an async SDK if suitable or a blocking adapter |
| File I/O | Reading certificates, configs, or large files | Use async APIs or a scheduler dedicated to I/O |
| Process I/O | Waiting on OS commands, reading stdout synchronously | Offload to a bounded worker and manage timeouts |
| Sleep/wait | `Thread.sleep`, `Future.get`, `CountDownLatch.await` | Avoid on the reactive path; use reactive delays or coordination |

Not every method that looks synchronous is necessarily blocking. Inspect the library contract and implementation. Conversely, a method that returns a `Mono` yet calls a blocking API eagerly inside its body can still block the event loop.

### 1.2. CPU-Bound vs. I/O-Bound Work

CPU-bound tasks such as cryptographic calculations or data compression need a scheduler designed for computation, typically the `parallel` scheduler with concurrency matched to CPU cores. Blocking I/O-bound tasks such as waiting on JDBC or a cloud SDK fit the `boundedElastic` scheduler.

Do not send all work onto the same scheduler without classification. If a CPU-bound scheduler is used for blocking calls, compute threads get tied up waiting on I/O. If `boundedElastic` is used for unbounded heavy CPU computation, thread counts can grow unnecessarily and make system behavior unpredictable.

## 2. Reactor Event Loops and Schedulers

Reactor separates pipeline definition from where the pipeline executes. A `Scheduler` determines which thread or thread pool runs scheduled callbacks.

Common schedulers:

| Scheduler | Purpose | Example usage |
|---|---|---|
| `immediate` | Runs immediately on the current thread | Special cases requiring direct execution |
| `single` | A single sequential thread | Tasks requiring serialization on one scheduler |
| `parallel` | CPU-bound work | Independent, non-blocking computation |
| `boundedElastic` | Blocking I/O work | JDBC or synchronous SDKs |
| Custom scheduler | Thread pool with application-defined limits | Isolating a specific backend or task group |

WebFlux does not require all code to run on a single thread. A pipeline can switch threads at scheduled boundaries. What must be avoided is running blocking operations on the event loop or on a scheduler not designed for I/O waiting.

## 3. Using `subscribeOn` to Offload a Blocking Source

A common pattern for wrapping a blocking call is `Mono.fromCallable` or `Mono.fromRunnable` combined with `subscribeOn(Schedulers.boundedElastic())`.

Example:

~~~java
public Mono<CloudDatabase> findDatabase(String databaseId) {
    return Mono.fromCallable(
                    () -> blockingCloudClient.findDatabase(databaseId)
            )
            .subscribeOn(Schedulers.boundedElastic());
}
~~~

`Mono.fromCallable` defers invoking the function until subscription. `subscribeOn` directs the source and upstream processing to run on the specified scheduler. As a result, the blocking call runs on `boundedElastic` instead of the event loop.

This is the key difference from calling the client before constructing the `Mono`. Never call a blocking SDK outside `fromCallable` and then wrap the result with `Mono.just`.

### 3.1. Wrapping a Sequence of Blocking Operations

If an operation consists of multiple dependent synchronous calls, the blocking sequence can be grouped into a single callable:

~~~java
public Mono<ProvisionResult> provisionDatabase(ProvisionCommand command) {
    return Mono.fromCallable(() -> {
                CloudDatabase database =
                        blockingCloudClient.createDatabase(command);

                blockingCloudClient.configureBackup(
                        database.id(),
                        command.backupPolicy()
                );

                return new ProvisionResult(
                        database.id(),
                        database.endpoint()
                );
            })
            .subscribeOn(Schedulers.boundedElastic());
}
~~~

In this example, the entire blocking call sequence runs on `boundedElastic`. There is no need to switch schedulers on every line. However, if individual steps need separate retries, timeouts, compensation, or operation persistence, split them into stateful workflow steps rather than bundling everything into one long callable.

### 3.2. Wrapping an Operation That Returns No Result

For a blocking `void` method, use `Mono.fromRunnable`:

~~~java
public Mono<Void> revokeCredential(String principalId) {
    return Mono.fromRunnable(
                    () -> blockingIdentityClient.revoke(principalId)
            )
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
~~~

The `Mono` completes only after the `revoke` call finishes. If the call throws an exception, the error is converted into an `onError` signal on the reactive pipeline.

Do not use `Mono.just` to wrap a call already evaluated beforehand. For instance, `Mono.just(blockingClient.delete(id))` would still invoke `delete` eagerly when the expression is evaluated.

## 4. How `subscribeOn` and `publishOn` Differ

Both operators can change the execution thread, but their scope of effect differs.

- `subscribeOn` affects subscription to the source and upstream operations.
- `publishOn` switches execution of downstream operators to the specified scheduler from that point onward.

Example:

~~~java
Mono.fromCallable(() -> blockingClient.fetchConfiguration())
        .subscribeOn(Schedulers.boundedElastic())
        .map(this::toDomainModel)
        .publishOn(Schedulers.parallel())
        .map(this::calculateSummary);
~~~

In this pipeline:

1. `fetchConfiguration` runs on `boundedElastic`.
2. `toDomainModel` is upstream of `publishOn` and usually continues on the thread emitting from the source.
3. `calculateSummary` runs on the `parallel` scheduler after the `publishOn` boundary.

Placing `publishOn` after a blocking call that already ran before creating the `Mono` cannot move that call onto another thread.

A common misleading pattern:

~~~java
CloudConfiguration config = blockingClient.fetchConfiguration();

return Mono.just(config)
        .publishOn(Schedulers.boundedElastic());
~~~

The `fetchConfiguration` call already finished before `publishOn` had any chance to act. Wrap the call in `fromCallable` and place `subscribeOn` on the source.

### 4.1. Choosing the Right Placement for `subscribeOn`

Typically, place `subscribeOn` close to the blocking source so the intent is clear:

~~~java
Mono.fromCallable(() -> legacySdk.describeResource(resourceId))
        .subscribeOn(blockingScheduler)
        .map(this::toResourceView);
~~~

There is no need to add multiple identical `subscribeOn` operators without a specific reason. Repeated scheduler hops do not automatically make a pipeline faster; they add scheduling overhead and make thread behavior harder to trace.

## 5. Default `boundedElastic` or a Dedicated Scheduler?

Reactor provides `Schedulers.boundedElastic()` for blocking work. This is a good choice when the application needs a simple way to isolate blocking calls with I/O wait times.

~~~java
return Mono.fromCallable(() -> legacyClient.loadResource(id))
        .subscribeOn(Schedulers.boundedElastic());
~~~

The default scheduler is managed by Reactor. Applications should not dispose this global scheduler within the lifecycle of a request or service bean.

### 5.1. When Should You Create a Dedicated Scheduler?

If the broker integrates multiple backend groups with different performance characteristics, dedicated schedulers provide load isolation. For example, a database management SDK may be much slower than a secrets management SDK. If both share one pool and the database API stalls, secret operations could end up waiting as well.

You can create a dedicated scheduler with thread and queue limits:

~~~java
@Configuration
public class BlockingSchedulerConfiguration {

    @Bean(destroyMethod = "dispose")
    public Scheduler cloudSdkScheduler() {
        return Schedulers.newBoundedElastic(
                16,
                500,
                "broker-cloud-sdk"
        );
    }
}
~~~

The numbers 16 threads and 500 queued tasks are illustrative values only. Choose them based on backend connection limits, API quotas, execution times, and container resources.

Spring manages the scheduler bean and calls `dispose` when the application context shuts down. Never create a new scheduler per request; doing so leaks threads and eliminates concurrency control.

### 5.2. Queue Limits Matter as Much as Thread Limits

A bounded elastic scheduler can queue tasks when threads are busy. If the queue is too large, requests may sit waiting for a long time before the backend call even begins. HTTP-layer timeouts can then occur before the backend ever receives the request.

Set appropriate queue limits and monitor:

- Active thread count.
- Queued task count.
- Queue wait time before execution starts.
- Number of tasks rejected by the scheduler.
- Execution duration of blocking calls.

If a scheduler becomes saturated, the broker should respond with a controlled overload error or throttle requests at the application layer instead of allowing the queue to grow unboundedly.

## 6. Designing Adapters for Blocking SDKs

Do not let blocking SDK details leak into controllers and domain services. Isolate them behind an adapter or gateway with a reactive contract.

Example:

~~~java
public interface CloudResourceGateway {
    Mono<CloudResource> find(String resourceId);

    Mono<CloudResource> create(CreateResourceCommand command);

    Mono<Void> delete(String resourceId);
}
~~~

Implementation wrapping the blocking SDK:

~~~java
@Component
public class BlockingCloudResourceGateway
        implements CloudResourceGateway {

    private final LegacyCloudClient client;
    private final Scheduler cloudSdkScheduler;

    public BlockingCloudResourceGateway(
            LegacyCloudClient client,
            Scheduler cloudSdkScheduler) {
        this.client = client;
        this.cloudSdkScheduler = cloudSdkScheduler;
    }

    @Override
    public Mono<CloudResource> find(String resourceId) {
        return Mono.fromCallable(
                        () -> client.find(resourceId)
                )
                .subscribeOn(cloudSdkScheduler);
    }

    @Override
    public Mono<CloudResource> create(
            CreateResourceCommand command) {
        return Mono.fromCallable(
                        () -> client.create(command)
                )
                .subscribeOn(cloudSdkScheduler);
    }

    @Override
    public Mono<Void> delete(String resourceId) {
        return Mono.fromRunnable(
                        () -> client.delete(resourceId)
                )
                .subscribeOn(cloudSdkScheduler)
                .then();
    }
}
~~~

Domain services can compose the gateway without knowing the SDK is blocking:

~~~java
public Mono<ProvisionResult> provision(
        ProvisionCommand command) {
    return cloudResourceGateway.create(
                    command.toCreateResourceCommand()
            )
            .map(resource ->
                    new ProvisionResult(
                            resource.id(),
                            resource.endpoint()
                    )
            );
}
~~~

This separation allows replacing the blocking SDK with a reactive SDK or `WebClient` in the future without changing business logic.

## 7. Combining Reactive and Blocking Steps in One Workflow

A service broker might use `WebClient` for one backend, R2DBC to persist operations, and a blocking SDK to configure resources. The entire workflow does not need to run on `boundedElastic`; only the blocking segment needs isolation.

Example:

~~~java
public Mono<ProvisionResult> provision(
        ProvisionCommand command) {

    return operationRepository.save(
                    OperationRecord.pending(command)
            )
            .flatMap(operation ->
                    cloudGateway.create(command)
                            .flatMap(resource ->
                                    operationRepository
                                            .markResourceCreated(
                                                    operation.id(),
                                                    resource.id()
                                            )
                                            .thenReturn(
                                                    new ProvisionResult(
                                                            operation.id(),
                                                            resource.id()
                                                    )
                                            )
                            )
            );
}
~~~

If `cloudGateway` is a blocking adapter that already applies `subscribeOn`, the R2DBC operations still execute on an appropriate reactive scheduler. Do not move the entire pipeline onto `boundedElastic` just because one adapter performs blocking I/O.

If synchronous JDBC is used instead of R2DBC, database operations must also be isolated from the event loop. You can use a dedicated JDBC repository adapter running on `boundedElastic`, or consider migrating persistence to R2DBC if the architecture requires end-to-end reactivity.

### 7.1. Do Not Arbitrarily Mix Reactive and JDBC Transactions

Reactive transaction managers usually manage transactions via the Reactor `Context`. JDBC transaction managers use thread-bound transaction contexts. Never assume a reactive transaction automatically spans a blocking JDBC call offloaded to another thread.

If a JDBC transaction is needed, execute the JDBC section inside a properly managed synchronous transaction boundary on the blocking scheduler. Do not hold a database transaction open while calling external cloud or HTTP APIs. Use operation records and outbox patterns to coordinate side effects across systems.

## 8. Limiting Concurrency and Protecting Backends

Moving blocking calls onto `boundedElastic` keeps the event loop unblocked, but it does not mean the broker can send unlimited requests to the backend.

For example, suppose a backend allows only 20 concurrent connections. If the scheduler has 100 threads and every thread calls the backend, the broker can exceed quotas or overload the backend.

Apply a per-backend bulkhead or semaphore:

~~~java
public Mono<CloudResource> find(String id) {
    return Mono.fromCallable(() -> client.find(id))
            .subscribeOn(cloudSdkScheduler)
            .transformDeferred(
                    BulkheadOperator.of(cloudBulkhead)
            );
}
~~~

This snippet illustrates Resilience4j Reactor integration; dependencies and configuration must match the library version in your application. A `Semaphore` or service-level concurrency cap can be used if Resilience4j is not present.

A pipeline processing multiple resources can limit concurrent tasks using `flatMap`:

~~~java
Flux.fromIterable(resourceIds)
        .flatMap(
                cloudGateway::find,
                8
        );
~~~

Here, at most eight reactive calls are subscribed concurrently through the gateway. Concurrency must align with scheduler capacity, connection pools, and backend quotas. Do not use `parallel()` as a substitute for limiting blocking I/O.

### 8.1. Backpressure Does Not Automatically Bound All Blocking Calls

Reactive Streams provides backpressure, but when an application bridges to imperative APIs or spawns hot tasks outside the pipeline, backpressure may not protect the backend.

Keep work in lazy `Publisher` form and avoid creating `Future` instances or manually submitting tasks before downstream demand arrives. Combine concurrency limits, queue capacity, and rate limits at adapter boundaries.

## 9. Timeouts and Cancellation

At least two kinds of timeouts must be distinguished:

- Reactor pipeline timeout: limits how long the subscriber waits.
- Client/backend timeout: limits connection, read, or execution time in the underlying library.

Example:

~~~java
public Mono<CloudResource> find(String id) {
    return Mono.fromCallable(() -> client.find(id))
            .subscribeOn(cloudSdkScheduler)
            .timeout(Duration.ofSeconds(5));
}
~~~

A Reactor timeout emits an error signal when the time limit is exceeded. However, that does not guarantee an in-flight blocking call immediately stops. Some libraries do not support thread interruption or cancellation. Therefore, always configure connect/read/request timeouts inside the SDK itself where available.

If a timeout occurs after the backend has executed a side effect, the outcome may be indeterminate. For create/delete operations, the broker must use an idempotency key or query the backend before retrying. Never treat a timeout as proof that the operation did not take place.

### 9.1. Cancellation Is Not a Rollback

A platform or client may close the connection after a request has been accepted. Canceling the reactive subscription does not automatically reclaim resources created at the backend.

For short synchronous operations, cancellation can stop subsequent steps if they have not started yet. For long provision/deprovision workflows, the broker should persist an operation durably and coordinate it with a worker. Never tie the entire lifecycle of a resource to the lifetime of an HTTP subscription.

If business-level cancellation needs to be supported, build a dedicated cancel command with a state machine that inspects the current step and triggers compensation. Never treat client disconnection as an implicit cancel command.

## 10. Retries and Errors When Calling Blocking SDKs

Retrying a blocking call is typically configured at the `Publisher` level:

~~~java
return Mono.fromCallable(() -> client.describe(resourceId))
        .subscribeOn(cloudSdkScheduler)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .filter(this::isTransientFailure)
        );
~~~

On retry, the callable is re-subscribed and the SDK is invoked again. This is safe only if the operation is read-only or the backend supports idempotency. Never automatically retry `create`, `charge`, `revoke`, or `delete` simply because an error looks transient.

Error classification:

| Error | Recommended handling |
|---|---|
| Connect timeout before request dispatch | May retry according to policy |
| HTTP 429 or rate limit | Honor `Retry-After`, reduce concurrency |
| HTTP 5xx | Limited retry if the operation is safe |
| Authentication/authorization | Do not retry blindly; fix credentials or permissions |
| Validation error | Do not retry; fix input |
| Timeout after sending create | Look up the resource or use an idempotency key |
| Cancellation | Do not automatically treat as backend failure or rollback |

Do not retry every exception. Limit retry attempts, apply exponential backoff with jitter, and emit metrics. For long-running tasks, persist retry state in the operation/queue rather than holding the HTTP request open.

## 11. Context Propagation and Logging

When a pipeline switches from an event loop to `boundedElastic`, the thread changes. Values stored in `ThreadLocal` such as MDC, security context, or request-scoped data may not automatically appear on the new thread.

In Reactor, per-subscription data should be passed using the Reactor `Context` instead of assuming a fixed thread. Example:

~~~java
Mono.deferContextual(context -> {
    String correlationId =
            context.get("correlationId");

    return Mono.fromCallable(
                    () -> client.describe(resourceId, correlationId)
            )
            .subscribeOn(cloudSdkScheduler);
});
~~~

This example reads the correlation ID from the Reactor `Context` and passes it explicitly to the SDK. If MDC or tracing integration is needed, use a context propagation mechanism compatible with your Reactor, Micrometer Tracing, and Spring versions.

Do not store tenant identity or permissions solely in `ThreadLocal` and expect them to propagate across schedulers automatically. Critical authorization data should be passed explicitly via commands or a verified security context.

Logs should include:

- `operation_id` and `instance_id`.
- Backend/provider name.
- Operation type.
- Scheduler wait duration and SDK call duration.
- Outcome or standardized error code.
- Correlation/trace ID.

Never log passwords, access tokens, or full sensitive parameter payloads.

## 12. Distinguishing Short Blocking Calls from Long Operations

`boundedElastic` is a mechanism to isolate blocking calls, not a durable workflow engine.

A scheduler is suitable for short blocking operations on the request path, such as reading metadata or calling an SDK to verify state. However, if provisioning a database takes several minutes, involves multiple steps, needs retries across restarts, or requires platform progress polling, persist an operation and delegate it to a durable worker.

| Characteristic | `boundedElastic` in request | Durable queue/worker |
|---|---|---|
| Duration | Short, bounded | Long or multi-step |
| Survives restart | Subscription is lost; does not self-recover | Operations and messages are durably persisted |
| Retry | Within the lifetime of the subscription | Scheduled retry policy with persisted state |
| Tracking | HTTP response | Operation/`last_operation` |
| Best suited for | Small blocking I/O with timeouts | Long-running provision, update, or deprovision |

A background worker can still call a blocking SDK. In that case, the worker needs its own bounded executor or scheduler, alongside operation records, leases, idempotency, and durable retries.

## 13. Testing to Detect Blocking on the Event Loop

A useful test is asserting the thread name inside the blocking adapter call:

~~~java
@Test
void blockingClientRunsOutsideReactorEventLoop() {
    AtomicReference<String> threadName = new AtomicReference<>();

    Mono<String> result = Mono.fromCallable(() -> {
                threadName.set(Thread.currentThread().getName());
                return "ok";
            })
            .subscribeOn(Schedulers.boundedElastic());

    StepVerifier.create(result)
            .expectNext("ok")
            .verifyComplete();

    assertThat(threadName.get())
            .doesNotContain("reactor-http");
}
~~~

Exact thread names depend on runtime and configuration, so real tests should verify against the configured scheduler or thread prefix rather than relying solely on a default name.

Scenarios to test:

- The callable executes only upon subscription.
- Blocking calls run on the chosen scheduler.
- Event loops continue serving other requests when the SDK is slow.
- Timeouts fire at the configured deadline.
- SDK errors translate into `onError` and are mapped properly.
- Retries occur only for permitted errors.
- Concurrency never exceeds bulkhead limits.
- Cancellation does not cause the broker to mark an operation as falsely successful.
- Context/correlation IDs propagate accurately.
- The scheduler is disposed when the application context closes.

You can use BlockHound in test environments to detect certain blocking calls on threads marked non-blocking. Ensure compatibility with your Reactor and library versions, and explicitly allow intentional blocking cases where appropriate.

## 14. Observing Schedulers and Diagnosing Bottlenecks

When latency rises, distinguish among:

- Blocked event loops.
- Saturated `boundedElastic` threads.
- Growing scheduler queues.
- Slow backends or quota throttling.
- Exhausted connection pools.
- CPU-bound computation saturating the `parallel` scheduler.

Metrics to track:

| Metric | Meaning |
|---|---|
| Blocking task duration | Execution duration of SDK/JDBC calls |
| Scheduler queue delay | Time tasks wait before starting |
| Active blocking threads | Number of threads actively executing blocking calls |
| Rejected task count | Number of tasks rejected by the scheduler |
| Backend timeout rate | Rate of SDK timeouts |
| Bulkhead rejected count | Calls rejected due to concurrency limits |
| Event loop latency | Event loop processing delay |
| Request latency | Broker endpoint latency |

Do not use instance IDs or tenant IDs as high-cardinality metric labels. Use bounded-value labels such as provider, operation type, and result.

During investigation, compare scheduler wait time against backend duration. If queue delay is high while backend latency is normal, the scheduler may lack capacity or be receiving too many tasks. If queue delay is low while backend latency is high, investigate the provider, network, and timeouts.

## 15. Common Implementation Mistakes

- **Calling the SDK before constructing the `Mono`:** blocking has already occurred on the current thread.
- **Using only `publishOn` after `Mono.just`:** cannot move an already-executed call onto another scheduler.
- **Using `parallel` for blocking I/O:** ties up threads reserved for CPU-bound work.
- **Using `@Async` arbitrarily:** spawns extra executors without clear bounds or lifecycle management.
- **Creating a scheduler per request:** causes thread leaks and breaks load control.
- **Unbounded queues:** tasks wait too long, inflating latency and memory usage.
- **Setting only a Reactor timeout:** the blocking SDK call can keep running after the subscriber times out.
- **Retrying non-idempotent creates:** creates duplicate resources after timeouts.
- **Calling `block()` inside a WebFlux handler:** blocks the event loop and breaks the reactive pipeline.
- **Calling `subscribe()` manually inside a service:** detaches side effects from caller lifecycle and error handling.
- **Holding a transaction open while calling cloud APIs:** holds connections/locks too long and introduces consistency risks.
- **Treating a scheduler as a durable queue:** in-flight work does not recover automatically after a process restart.

## 16. Process for Applying in Spring Cloud Service Broker

When integrating an infrastructure library into the broker, follow these steps:

1. Check whether the API is genuinely non-blocking.
2. If a stable reactive/async API exists, prefer it.
3. If a blocking SDK must be used, isolate it in an adapter.
4. Wrap the call with `Mono.fromCallable`, `fromRunnable`, or an appropriate `Publisher` factory.
5. Apply `subscribeOn` with `boundedElastic` or a dedicated scheduler.
6. Configure thread, queue, and concurrency limits aligned with backend quotas.
7. Configure timeouts at both the SDK level and the reactive pipeline level.
8. Retry only safe operations or those protected by an idempotency key.
9. Propagate correlation and security contexts explicitly.
10. Never call `block` or manual `subscribe` inside handlers.
11. Use durable operations/queues for long-running workflows.
12. Test threads, timeouts, cancellation, retries, and overload behavior.
13. Monitor scheduler queue delay, backend latency, and event loop responsiveness.

## Conclusion

In WebFlux, blocking calls must be isolated from the Reactor event loop. For short I/O operations, wrap the SDK with `Mono.fromCallable` or `fromRunnable` and apply `subscribeOn` using `boundedElastic` or a bounded dedicated scheduler. `publishOn` only switches downstream operators; it cannot fix a blocking call that already ran before the `Publisher` was created.

In Spring Cloud Service Broker, keep blocking boundaries inside adapters, limit concurrency to backend capacity, configure both Reactor and SDK timeouts, and retry only when safe. Schedulers allow blocking calls to execute without stalling the event loop; they do not replace durable operation records and workers for long-running provision, update, or deprovision workflows.
