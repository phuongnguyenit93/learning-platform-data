# ReactiveRedisTemplate and Non-Blocking Rules

`ReactiveRedisTemplate` exposes Redis operations as `Mono` and `Flux`. Instead of holding a Java thread waiting for each network response, the application describes a processing pipeline so data and completion signals flow to the next step. This model fits an end-to-end asynchronous I/O pipeline, such as a Spring WebFlux API using Redis alongside a reactive data source.

Returning a `Mono` does not automatically guarantee non-blocking execution. A JDBC call, `Thread.sleep()`, `Future.get()`, or `.block()` inside the pipeline can still block an I/O thread and slow down many concurrent requests. You must understand when commands execute, who subscribes, which steps may block, and how to bound in-flight operations.

The examples use Spring Data Redis 3.2, Reactor, and Lettuce as the API baseline. They focus on execution structure and resource boundaries rather than assuming every library version shares identical defaults.

## 1. Mono, Flux, and a Redis Command

Operations typically take these shapes:

| API | Result Type | Meaning |
|---|---|---|
| `opsForValue().get(key)` | `Mono<V>` | Zero or one value |
| `opsForValue().set(key, value)` | `Mono<Boolean>` | Completion result of the write command |
| Multi-element operations | `Flux<T>` or `Mono` holding a result collection per API | A sequence of results requiring demand and error handling |

A `Mono` is not the data itself. It represents a computation that can emit a value, complete empty, or terminate with an error.

```text
Mono<String>
    -> onNext(value), then onComplete
or
    -> onComplete with no value
or
    -> onError(error)
```

Reactive Streams does not emit `null` as an element. A cache miss is normally represented by an empty completing `Mono`, distinct from a connection error and distinct from a stored empty string.

Never use `Mono.just(null)` or return `null` from a `map` function to represent a cache miss. If a custom deserializer cannot produce a valid value, handle it according to the data contract rather than turning corrupted bytes into a null element.

## 2. Reactive Connection Infrastructure

In a project using Spring Boot's BOM or dependency management:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-data-redis-reactive")
```

Spring Data Redis's reactive path requires an implementation that supports reactive APIs; Lettuce is the corresponding choice in these examples. Do not swap in a synchronous-only client and assume the template retains the same I/O model.

A String template can be configured explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.core.ReactiveRedisTemplate;
import org.springframework.data.redis.serializer.RedisSerializationContext;

@Configuration(proxyBeanMethods = false)
public class ReactiveRedisConfiguration {
    @Bean("reactiveTextRedisTemplate")
    ReactiveRedisTemplate<String, String> reactiveTextRedisTemplate(
            ReactiveRedisConnectionFactory connectionFactory) {
        return new ReactiveRedisTemplate<>(
                connectionFactory,
                RedisSerializationContext.string());
    }
}
```

A `ReactiveStringRedisTemplate` is also a convenient choice for String data. For DTOs, define an appropriate serialization context; generic type parameters do not select JSON automatically.

Factories, clients, and templates should have an application-level lifecycle managed by the container. Do not instantiate them per subscription or per request. Services using injected beans must not close the factory after a read.

## 3. Building a Pipeline Differs from Executing It

Most operations are described as publishers and execute only upon subscription. In WebFlux, the framework subscribes to the publisher returned by the controller.

```java
Mono<String> result = redis.opsForValue().get("product:815:name");
```

This line does not mean the caller already has the product name. It constructs a pipeline that must be chained into the final execution flow.

An important consequence is that a publisher may be subscribed to multiple times. For operations with side effects, each subscription or retry can re-execute the operation. Do not treat a `Mono` variable like an already-executed future running once unless you have deliberately designed sharing/caching and understand its implications.

### 3.1. Return Publishers to the Application Boundary

A controller can return the reactive pipeline directly:

```java
@GetMapping("/products/{id}/cached-name")
Mono<ResponseEntity<String>> cachedName(@PathVariable String id) {
    return cache.findName(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
}
```

`cache.findName` returns `Mono<String>`. The annotations and `ResponseEntity` come from Spring Web. The framework manages subscription and propagates completion or error signals to the HTTP response.

Never call `subscribe()` inside a service just "to make Redis run" and then return an empty `Mono` or immediate success. A detached subscription can keep running after the request is cancelled, lose error linkage, and fall outside the completion boundary the caller expects.

A background processor may own a subscription, provided it has an explicit lifecycle, load limits, error handling, and clean shutdown. That is an application boundary with clear ownership, not a justification to call `subscribe()` arbitrarily inside service methods.

## 4. map, flatMap, and then Express Different Dependencies

| Operator | When to Use | Key Points |
|---|---|---|
| `map` | Transform a value using a function returning a plain value | The function should not perform blocking I/O |
| `flatMap` | Next step returns a `Mono`/Publisher | Chains the asynchronous step into the same pipeline |
| `switchIfEmpty` | Pick an alternative source if no value was emitted | Cache miss differs from error |
| `then` | Wait for source completion, then run the next step | Discards previous value |
| `thenReturn` | Wait for completion, then emit an already-known value | Useful when a write must finish before returning data |

Structurally wrong:

```java
Mono<Mono<Boolean>> nested = redis.opsForValue()
        .get(sourceKey)
        .map(value -> redis.opsForValue().set(targetKey, value));
```

Here `map` produces a publisher nested inside the value rather than chaining the write step into the pipeline as intended.

Use:

```java
Mono<Boolean> copied = redis.opsForValue()
        .get(sourceKey)
        .flatMap(value -> redis.opsForValue().set(targetKey, value));
```

If the source is empty, the `flatMap` function does not run. If a distinct result is needed when the key is missing, handle it explicitly with `switchIfEmpty`, `defaultIfEmpty`, or a suitable result contract.

Do not use `doOnNext(value -> save(value).subscribe())` to create dependencies. `doOnNext` is intended for brief observation such as recording metrics, not for replacing an I/O step that the pipeline must await.

## 5. Cache-Aside with Reactive Pipelines

Assume `ReactiveProductSource.findName(id)` is a truly reactive source returning a `Mono` without executing blocking I/O at publisher assembly time.

```java
interface ReactiveProductSource {
    Mono<String> findName(String id);
}
```

A minimal cache-aside flow:

```java
Mono<String> findName(String id) {
    String key = "catalog:v1:name:" + id;

    return redis.opsForValue().get(key)
            .switchIfEmpty(Mono.defer(() ->
                    source.findName(id)
                            .flatMap(name -> redis.opsForValue()
                                    .set(key, name, Duration.ofMinutes(5))
                                    .thenReturn(name))));
}
```

`Mono.defer` ensures the source branch is created only when needed at execution time rather than eagerly during pipeline assembly. `flatMap` chains the cache write, and `thenReturn` emits the name only after the write completes.

This example propagates cache write errors to the caller. If caching is optional, apply a narrower error policy directly on the cache operation; never wrap the entire chain in an outer `onErrorResume` that swallows failures from the source of truth too.

Example of a policy ignoring only Redis connection failures on cache read:

```java
Mono<String> cached = redis.opsForValue().get(key)
        .onErrorResume(RedisConnectionFailureException.class, error -> {
            recordCacheReadFailure(error);
            return Mono.empty();
        });
```

Metric-recording calls in the example represent application components. Serialization errors, wrong-type key errors, or permission errors must not be automatically treated as cache misses. Timeouts should also be classified by policy, as not every failure is a transient connection error of the same kind.

If you choose to ignore an acceptable cache write failure, attach the fallback branch directly to the cache-write publisher, record the metric, and return the source result per contract. Never allow an error from `source.findName` to turn into a false success response.

### 5.1. Cache Stampede Still Exists

Multiple concurrent requests missing the same key can hit the backing data source simultaneously. Reactive execution does not automatically coalesce requests by key or create a distributed lock.

Reactor's `cache()` operator caches publisher signals in memory according to operator policy; it does not write to Redis and does not coordinate across application instances. Using it carelessly can also retain empty results or errors unintentionally.

You must still design TTLs, source load limits, per-key coordination, or stale-data policies if business requirements call for them. Do not raise concurrency unboundedly just because every call returns a `Mono`.

## 6. Calls That Must Never Run on I/O Threads

Common blocking pitfalls include:

```java
String value = redis.opsForValue().get(key).block();
Thread.sleep(1000);
Result row = jdbcRepository.findById(id);
Result response = blockingHttpClient.call();
future.get();
```

The issue is not limited to obvious method names. A `decodeAndEnrich` helper calling a synchronous database inside `map` still blocks even if its name hides it.

An I/O thread typically serves many connections or requests. When blocked waiting on one operation, unrelated tasks sharing that thread also stall. Increased latency does not necessarily come from Redis itself.

### 6.1. Mono.just Does Not Defer a Blocking Call

```java
Mono<Result> result = Mono.just(blockingRepository.load(id));
```

Java must evaluate `load(id)` before calling `Mono.just`. The blocking work has already happened on the caller thread.

How to wrap a legacy synchronous boundary intentionally:

```java
Mono<Result> result = Mono
        .fromCallable(() -> blockingRepository.load(id))
        .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers invocation; `subscribeOn` shifts execution of that source onto a scheduler suited for blocking tasks. This isolates a synchronous boundary—it does not turn JDBC or a legacy HTTP client into non-blocking I/O.

Schedulers and downstreams still have finite capacity. Control task counts, queues, and deadlines; if you send more work than the database can handle, shifting threads merely relocates where tasks wait.

Do not try to fix `Mono.just(blockingCall())` by placing `publishOn` afterward: the call already ran before the publisher was created.

## 7. subscribeOn and publishOn

These two operators serve distinct roles:

| Operator | Conceptual Effect |
|---|---|
| `subscribeOn` | Chooses where subscription and upstream source execution run per Reactor rules |
| `publishOn` | Switches where downstream signal processing runs after that point |

For reactive Redis, which already uses asynchronous I/O, there is no need to place every command onto `boundedElastic`. Unnecessary scheduler hops add overhead and obscure execution flow.

For heavy CPU transformations, you can shift that transformation onto a bounded executor or appropriate scheduler. For a legacy blocking step, isolate it cleanly with `fromCallable` and a suitable scheduler.

Do not treat a scheduler as a blanket promise that every upstream and downstream operator is isolated. Inspect operator placement and source behavior. Client or operator callbacks can run on the thread delivering the completion signal.

Metrics and logging inside `doOnNext` or `doOnError` must also be fast. A slow synchronous logger or network error reporter can become a blocking point if invoked directly on an I/O thread.

## 8. Bounding Concurrency and Demand

Example reading multiple IDs:

```java
Flux<String> names = Flux.fromIterable(productIds)
        .flatMap(id -> cache.findName(id), 32);
```

The concurrency limit `32` bounds inner publishers for that single subscription. It is not an application-wide cap. If 1,000 independent requests execute this snippet simultaneously, total concurrent operations can still be large.

Consider:

- Limits on active requests or background jobs.
- Concurrency per batch and across the entire service where needed.
- Connection capacity, client queues, and downstream limits.
- Payload sizes and buffered result sets.
- Overload behavior: throttling, rejection, or durable deferral.

Reactive backpressure does not mean Redis can instantly cancel already-sent commands or eliminate buffers. An unbounded `onBackpressureBuffer` simply turns pressure into growing memory usage.

`limitRate` adjusts upstream demand along a segment of the pipeline; it is not a global Redis QPS rate limiter across all callers. If a QPS cap is needed, design that rate limiter explicitly.

### 8.1. Emission Order vs. Side-Effect Order

`flatMap` allows inner tasks to complete out of input order. `concatMap` processes inner publishers sequentially when strict sequential execution is required.

`flatMapSequential` preserves downstream emission order while still executing inner publishers concurrently. Therefore, it does not guarantee that side effects for record 1 execute before record 2.

If business ordering is required per entity (e.g., per order), enforce sequential execution per entity or perform version checks—do not look only at final response order.

## 9. Timeouts, Retries, and Side Effects

A read operation can be wrapped with bounded retries:

```java
Mono<String> readWithBudget(String key) {
    return Mono.defer(() -> redis.opsForValue().get(key))
            .timeout(Duration.ofMillis(150))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(20))
                    .maxBackoff(Duration.ofMillis(80))
                    .filter(this::isTransientReadFailure))
            .timeout(Duration.ofMillis(500));
}
```

This example uses `reactor.util.retry.Retry`. The error classifier must be defined by the application; never retry permission errors, wrong-type errors, or undecodable data as though they were transient outages.

The inner `timeout` before `retryWhen` applies to each individual attempt in this structure. The outer `timeout` enforces an overall budget. These numbers merely illustrate operator placement and must match client timeouts, SLOs, and real traffic.

Retrying re-subscribes to the source. For `GET`, that is generally acceptable under read semantics. For `INCR`, `LPUSH`, write scripts, or payment workflows, re-subscribing can apply side effects a second time.

```text
Client sends INCR
Redis increments successfully
Response is lost
Client times out and retries
Redis increments a second time
```

Use operation IDs, idempotency, or reconciliation whenever outcomes are uncertain. A Reactor timeout or cancellation does not roll back a Redis command that was already dispatched.

When an HTTP client disconnects, WebFlux can cancel the subscription. That does not prove server-side Redis changes were prevented. Write paths must be safe even if the caller stops waiting for the response.

## 10. Do Not Detach Processing from Message Acknowledgment

With Streams, a handler should sequence processing before acknowledgment:

```java
Mono<Void> processRecord(StreamRecord record) {
    return handleIdempotentlyAndCommit(record)
            .then(acknowledge(record))
            .then();
}
```

The types and helper methods here represent application-layer pseudocode. `handleIdempotentlyAndCommit` completes only after the defined commit condition succeeds; `acknowledge` returns the publisher for acknowledgment.

Broken responsibility ordering:

```java
handleIdempotentlyAndCommit(record).subscribe();
return acknowledge(record).then();
```

In this broken form, acknowledgment can complete before business processing finishes. If the process crashes or the handler fails, the consumer group may lose automatic redelivery for the unfinished work.

`doFinally` is also not the right place for default acknowledgment, as it runs on completion, error, or cancellation signals alike. Use it for resource cleanup or observability, never to assert business success.

If processing succeeds but acknowledgment fails, the message may be redelivered. Idempotency remains just as necessary in the reactive model as in synchronous consumers.

## 11. Blocking Redis Commands vs. Blocking Java Threads

A command like `XREADGROUP BLOCK` can be supported by an asynchronous client API without holding an application thread while waiting for the reply. However, on the Redis side, that connection is still blocked waiting for data per command semantics.

Therefore, avoid carelessly sharing the same connection path between long-waiting read loops and low-latency short commands. Reader resources, Redis block timeouts, client command timeouts, and reader shutdown must be managed according to client and framework capabilities.

Do not assume that because a method returns `Flux`, the number of blocking read loops or connections can grow without limit. Bounding subscriptions and partitions is part of the design.

If a consumer dies, pending entries are not automatically reclaimed just because a new subscription reads `>`. You still need pending-entry monitoring, claiming, and safe reprocessing.

## 12. Context and Transactions Do Not Automatically Follow ThreadLocal

Reactive chains can hop across threads during execution. State stored in `ThreadLocal` under a synchronous request model cannot be relied upon across steps.

Reactor `Context` and framework tracing/security integrations propagate context along the subscription. Use framework-supported mechanisms instead of storing user IDs or correlation IDs in thread-local variables and assuming they remain present.

Similarly, a thread-bound synchronous transaction manager does not automatically span an entire publisher returned after the Java method exits. Reactive transactions require a reactive transaction manager and reactive scope.

A transaction in a reactive relational database also does not automatically form an atomic transaction with Redis. Using `TransactionalOperator` or `@Transactional` must be understood in terms of which resource managers actually participate—not because every operation returns a `Mono`.

For workflows updating both Redis and a database, design idempotency, an outbox, or an appropriate recovery path. Reactive execution changes how I/O waits and composes; it does not erase transaction boundaries between systems.

## 13. Classifying Errors and Keeping Completion Signals Honest

Error categories should be kept distinct:

| Error Category | Handling Approach |
|---|---|
| Cache miss | Alternative source branch per business logic |
| Temporary connection loss | Bounded retry or fallback where permitted |
| Timeout with uncertain write outcome | Idempotency or reconciliation |
| Type mismatch or serializer error | Fix the data contract and record clearly |
| Permission or authentication error | Fix configuration/credentials; do not hot-retry |
| Business error | Return defined domain error or result |
| Executor overload or concurrency limit | Reject or shed load per policy |

Never place `onErrorResume(error -> Mono.empty())` across every chain just to make dashboards look clean. Callers will be unable to distinguish missing data from an unreadable store.

`onErrorContinue` is not a universal recovery tool for every operator. When handling elements independently, scope error handling directly to each element's inner operation so you preserve IDs and per-item failure outcomes per contract.

With `Mono.doOnSuccess`, an empty completion also invokes the callback with a `null` argument. Never count every `doOnSuccess` invocation as a cache hit. `doOnNext` is better suited for counting an actually emitted value; errors and empty completions should be tracked separately.

## 14. Observing a Reactive Flow

Useful metrics include:

- Active requests or active subscriptions.
- In-flight Redis operations and queued items waiting for execution.
- End-to-end latency, Redis latency, and downstream processing time.
- Retries, timeouts, cancellations, and errors by category.
- Scheduler utilization for explicitly permitted blocking boundaries.
- Rejected tasks, queue depths, and executor wait times.
- Cache hits, misses, and policy-governed cache read/write errors.
- For Streams, pending counts, business completion rate, and post-commit ack errors.

If Redis executes quickly while the API is slow, inspect blocked I/O threads, heavy callbacks, scheduler queues, or downstream bottlenecks. The reactive model does not remove the need to break down latency by stage.

Never put unbounded event IDs into metric labels. Carry per-item identifiers in structured logs or traces via context, keeping metric tags bounded.

## 15. Verifying Non-Blocking Rules

`StepVerifier` can subscribe and assert signals at test boundaries:

```java
StepVerifier.create(cache.findName("815"))
        .expectNext("Keyboard")
        .verifyComplete();
```

This example assumes test data is prepared and uses `reactor.test.StepVerifier`. Verify more than just the value-present happy path:

1. A missing key yields an empty signal or the expected fallback.
2. Connection failures are not turned into cache misses outside policy.
3. Cache writes complete before returning success if required by the contract.
4. No future or publisher is subscribed to in a detached fire-and-forget call inside services.
5. Legacy blocking sources execute strictly within their designated scheduler boundary.
6. Concurrency remains bounded under high concurrent request load.
7. Write timeouts do not trigger retries that duplicate side effects.
8. Cancellation is not misinterpreted as a Redis rollback.
9. Stream ACKs are sent only after commit or durable handoff.
10. Invalid payloads and serializer failures surface as errors rather than emitting null.

In tests or intentionally synchronous CLI programs, waiting at the outer boundary may be appropriate. What must be avoided is calling `.block()` inside an event-loop processing path and treating it as normal reactive code.

A well-designed `ReactiveRedisTemplate` pipeline keeps all asynchronous dependencies chained together, never blocks I/O threads, bounds concurrency, and surfaces errors and completion states truthfully. These rules let you leverage non-blocking I/O while keeping clear ownership over data integrity, retries, and recovery in Redis.
