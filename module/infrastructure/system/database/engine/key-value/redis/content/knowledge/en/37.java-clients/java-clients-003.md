# Synchronous, Asynchronous, and Reactive Commands

## Scope and Objectives

In the **Java and Clients** chapter, this lesson explains the three ways to call Redis from Java: synchronous, asynchronous, and reactive. The main differences lie in how results are awaited, how steps are composed, how errors propagate, and how in-flight work is controlled. They do not change the semantics of Redis commands such as `GET`, `SET`, `INCR`, or `XADD`.

After this lesson, you can:

- Choose an API style that fits your application's execution model.
- Distinguish between creating a future, creating a publisher, and actually sending a command.
- Chain dependent commands without blocking the event loop.
- Handle missing values, errors, timeouts, retries, and connection lifecycles within the right scope.
- Bound concurrency instead of creating unlimited pending requests.

Examples consistently use **Lettuce**, a Java client that supports all three API styles. This allows comparing execution models without switching libraries at the same time. Other clients or frameworks such as Spring Data Redis have their own abstractions and require checking the corresponding APIs. See the [Lettuce guide](https://redis.io/docs/latest/develop/clients/lettuce/).

## 1. The Same GET, Three Ways to Receive the Result

Suppose Redis stores a user's name at key `demo:{profile}:42:name`.

| API Style | Typical Return Type | Does the Calling Thread Wait for the Result? | How to Compose the Next Step |
|---|---|---|---|
| Synchronous | `String`, `Long`, collection | Yes | Next Java statement |
| Asynchronous | `RedisFuture<T>`, `CompletionStage<T>` | No, unless a waiting method is called | `thenApply`, `thenCompose`, `thenCombine` |
| Reactive | `Mono<T>`, `Flux<T>` | No, if the chain is kept non-blocking | `map`, `flatMap`, `then`, `concatMap` |

```text
Synchronous:
caller -> send GET -> wait for response -> receive String -> continue

Asynchronous:
caller -> call GET -> receive future -> do other work
                            -> when complete, run dependent step

Reactive:
caller -> build publisher -> return publisher to caller
subscriber -> subscribe and request demand -> execute -> receive result signals
```

All three still go through encoding, connection, network, Redis, and decoding. Being asynchronous does not automatically turn a heavy command on Redis into a light one. Reactive also does not mean every transformation runs on a new thread.

### Two Different Types of Blocking

- **Caller-side blocking:** `sync.get(...)`, `future.get()`, `join()`, or `Mono.block()` holds the calling thread to wait.
- **Redis-side blocking commands:** `BLPOP`, `BLMOVE`, `XREAD ... BLOCK` can hold the connection waiting for a condition on the server.

Calling `BLPOP` via the async API avoids blocking the caller while waiting, but the connection is still serving a blocking command. Other commands on that connection may be affected. Do not use the two meanings of "blocking" interchangeably.

## 2. Environment and Obtaining the APIs

### 2.1. Illustrative Library Versions

The examples use Java 17 or higher and the Lettuce 7.9.0.RELEASE API. The reactive section uses Reactor Core; below is a pinned dependency baseline for illustration, not a requirement to always use these versions for every project:

```xml
<dependencies>
    <dependency>
        <groupId>io.lettuce</groupId>
        <artifactId>lettuce-core</artifactId>
        <version>7.9.0.RELEASE</version>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-core</artifactId>
        <version>3.8.7</version>
    </dependency>
</dependencies>
```

If the project uses a framework BOM, pick the compatible version set from the BOM and inspect the dependency tree rather than overriding versions piecemeal. API examples are verified against the [Lettuce guide](https://redis.io/docs/latest/develop/clients/lettuce/) and the [Lettuce project build configuration](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/pom.xml).

From Lettuce 7.8, the `reactive()` accessor is marked deprecated and replaced by `commands(RedisReactiveCommands.factory())`. The examples in this lesson use the new approach; see [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

### 2.2. One Connection, Different Interfaces

```java
RedisCommands<String, String> sync = connection.sync();
RedisAsyncCommands<String, String> async = connection.async();
RedisReactiveCommands<String, String> reactive =
    connection.commands(RedisReactiveCommands.factory());
```

Obtaining an interface does not mean opening an extra connection. These are views for interacting with an existing connection. Do not infer that using both sync and reactive creates two independent network paths. The API reference is in [StatefulRedisConnection](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/api/StatefulRedisConnection.java).

For regular commands, Lettuce supports connection sharing according to the library's design. Stateful operations such as transactions, database switching, flush control, and Redis blocking commands require isolation or separate coordination. See [Lettuce Asynchronous API](https://redis.github.io/lettuce/user-guide/async-api/).

## 3. Synchronous API: Easy-to-Follow Control Flow

### 3.1. Calling Commands and Checking Results

```java
String status = sync.set(
    "demo:{profile}:42:name",
    "Ada",
    SetArgs.Builder.ex(60)
);

String name = sync.get("demo:{profile}:42:name");
if (name == null) {
    System.out.println("No data");
} else {
    System.out.println(name);
}
```

`SET` with `EX` writes the value and sets the TTL in a single command. There is no need to split `SET` and `EXPIRE` and risk an error between them leaving a key without expiration. Option semantics are described at [SET](https://redis.io/docs/latest/commands/set/).

The calling thread waits for each result, making it straightforward to write sequentially: validate input, call Redis, handle result, and catch exceptions. This can be a good choice for admin tools, moderate batches, or imperative applications.

### 3.2. Waiting Cost Is Not Just Redis Execution Time

The time the caller is held can consist of:

```text
waiting for client resource
+ encode and send
+ network
+ queue and execution on Redis
+ receive and decode
+ scheduling caller wakeup
```

A synchronous loop calling one GET and then waiting before calling the next GET does not overlap the wait times of those requests. However, do not switch everything to async for that reason alone: sometimes using multi-key commands like `MGET`, changing the data model, or reducing round trips is enough. With Redis Cluster, you also need to consider multi-key constraints and how the client routes commands. See [MGET](https://redis.io/docs/latest/commands/mget/).

### 3.3. When Is the Synchronous Approach Appropriate?

If the application layer already waits in an imperative model and the load does not exhaust resources, sync is often easy to read and operate. With Java 21 or later, virtual threads can reduce the cost of holding platform threads in some designs, though they do not reduce command counts, bytes, or load on Redis. Concurrency and wait-time limits are still required.

Do not call the sync API directly on the event loop of a non-blocking system expecting that Netty underneath will protect the calling thread automatically. The sync API is intentionally designed to wait for the result.

## 4. Asynchronous API: Receive a Handle First, Compose Results Later

### 4.1. What Is `RedisFuture`?

```java
RedisFuture<String> future = async.get("demo:{profile}:42:name");
```

With the async API, calling the method creates and dispatches the work through the client without waiting for Redis's response. `RedisFuture<T>` provides waiting and step composition via `CompletionStage<T>`. You do not need to call `get()` to "start" the command. See [Lettuce Asynchronous API](https://redis.github.io/lettuce/user-guide/async-api/).

If immediately afterward you write:

```java
String name = future.get();
```

the caller is blocked again. This usage can be intentional at batch boundaries or in command-line tools, but it no longer keeps the calling thread non-blocking at that point.

### 4.2. Chaining Dependent Commands with `thenCompose`

To write first and read only after completion:

```java
CompletionStage<String> savedName = async.set(
        "demo:{profile}:42:name",
        "Ada",
        SetArgs.Builder.ex(60)
    )
    .thenCompose(ignored -> async.get("demo:{profile}:42:name"));
```

`thenCompose` is used when the next step also returns a stage. If you use `thenApply` to return a future, the result type becomes nested, such as `CompletionStage<RedisFuture<String>>`, and error or completion composition behaves differently than usually intended.

The chain above coordinates dependency on the client side. It does not make `SET` and `GET` a transaction: another client can still write to the key between the two commands.

### 4.3. Combining Independent Commands

```java
RedisFuture<String> nameFuture =
    async.get("demo:{profile}:42:name");
RedisFuture<String> cityFuture =
    async.get("demo:{profile}:42:city");

CompletionStage<String> summary = nameFuture.thenCombine(
    cityFuture,
    (name, city) -> String.valueOf(name) + " / " + String.valueOf(city)
);
```

Both commands are invoked before waiting for results. This allows multiple in-flight requests, often related to pipelining. It does not prove the two Redis commands execute in parallel on the server, nor does it create an atomic snapshot of the two values.

Use `thenCombine` when two independent results are both needed to compute the next result. If step B must depend on A's value, use a dependent chain instead of firing B prematurely.

### 4.4. Callbacks Can Run on I/O Threads

Lettuce typically completes futures from the Netty event loop. Callbacks without the `Async` suffix may run directly on the completing thread or, depending on registration timing, on the thread attaching the callback. Do not assume every callback has its own worker.

A small transformation can use `thenApply`. Blocking or long-running work needs an appropriate executor:

```java
CompletionStage<Profile> profile = async.get(key)
    .thenApplyAsync(this::decodeAndValidate, applicationExecutor);
```

`Profile`, `decodeAndValidate`, and `applicationExecutor` are application components in the example. The executor must be bounded and lifecycle-managed. Do not assume the common pool is appropriate for all blocking database, file, or HTTP calls.

The semantics of `Async` stages and executors are described in [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

### 4.5. Avoid Nested Waiting Inside Callbacks

A pattern that easily causes stalls or deadlocks in an event-loop context:

```java
CompletionStage<String> wrong = async.get(keyA)
    .thenApply(value -> async.get(keyB).toCompletableFuture().join());
```

The callback holds a thread needed to process subsequent responses. Replace it by chaining stages:

```java
CompletionStage<String> better = async.get(keyA)
    .thenCompose(value -> async.get(keyB));
```

If result B also needs to carry A along, you can pass a record or an object holding both values down the chain; there is no need to block to fetch B.

## 5. Reactive: Results Represented as Signal Streams

### 5.1. `Mono` and `Flux`

- `Mono<T>` represents at most one element, completing empty or with an error.
- `Flux<T>` represents a sequence of zero to many elements, either finite or ongoing.

Reactive Streams have `onNext`, `onComplete`, and `onError` signals along with subscriber demand. See [Mono](https://projectreactor.io/docs/core/release/reference/coreFeatures/mono.html) and [Flux](https://projectreactor.io/docs/core/release/reference/coreFeatures/flux.html).

For Lettuce GET:

```java
Mono<String> name = reactive.get("demo:{profile}:42:name");
```

Creating publishers for regular commands is lazy: a subscription and appropriate demand are required for the command to execute. Seeing no effect after merely assembling a chain may be because nothing subscribed yet.

Scope note: not every publisher in the ecosystem is cold. Pub/Sub has hot event sources and different semantics. Do not apply GET's rules to all reactive sources without checking.

### 5.2. Missing Values Complete Empty

| GET API | Missing Key |
|---|---|
| Sync | Returns `null` |
| Async | Future completes with `null` |
| Reactive | `Mono` completes without `onNext` |

Reactive Streams do not use a `null` element to represent missing data. With reactive GET, do not write logic expecting `map(value -> value == null)` to handle a cache miss; `map` is not called when the Mono is empty. Missing-value semantics are described in [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

Provide a default value:

```java
Mono<String> displayedName = reactive.get(key)
    .defaultIfEmpty("<missing>");
```

Or switch to another source:

```java
Mono<String> name = reactive.get(key)
    .switchIfEmpty(Mono.defer(() -> loadNameFromDatabase(key)));
```

Here `loadNameFromDatabase` must return `Mono<String>` per the application contract. `defer` postpones calling the fallback-creating function until subscribing to the fallback is actually needed.

### 5.3. Chaining Dependencies and Choosing Operators

Write then read:

```java
Mono<String> savedName = reactive.set(
        key,
        "Ada",
        SetArgs.Builder.ex(60)
    )
    .then(reactive.get(key));
```

`then` waits for successful completion of the prior step and switches to the next publisher. If the write step errors, the read step does not run in this chain. The GET publisher is constructed beforehand but remains cold, so constructing it has not yet sent GET.

| Operator | Purpose |
|---|---|
| `map` | Synchronously transform one value into another |
| `flatMap` | Map a value to a publisher and merge results |
| `then` | Discard previous value, wait for completion, then run the next step |
| `switchIfEmpty` | Switch source when upstream completes empty |
| `onErrorResume` | Choose a fallback source on error |
| `doOnNext`, `doOnError` | Observe signals without replacing main handling |

Do not use `map` and return a `Mono` when you want a flat result; that creates a nested publisher layer similar to the nested future problem.

### 5.4. Who Subscribes?

In a reactive application, the service layer typically returns `Mono` or `Flux` to the caller. The framework or application boundary is responsible for subscribing.

```java
public Mono<String> findName(String userId) {
    return reactive.get("demo:{profile}:" + userId + ":name");
}
```

Do not subscribe inside the service and return a dummy result before the work completes. Manual subscribe fits a boundary with clear ownership of errors, cancellation, and lifecycle, not as the default way to connect services.

A reactive pipeline does not automatically spawn a separate thread per step. Execution location depends on the source and schedulers; see [Reactor Threading and Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html).

## 6. One Program Comparing All Three API Styles

The following example uses unauthenticated local Redis for learning in a private environment. Real systems must configure addresses, TLS, permissions, and secrets according to the deployment environment.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import io.lettuce.core.api.sync.RedisCommands;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public final class ApiStylesDemo {
    public static void main(String[] args) throws Exception {
        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
            .withTimeout(Duration.ofSeconds(2))
            .build();
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> sync = connection.sync();
            RedisAsyncCommands<String, String> async = connection.async();
            RedisReactiveCommands<String, String> reactive =
                connection.commands(RedisReactiveCommands.factory());

            String key = "demo:{api-styles}:name";

            sync.set(key, "sync", SetArgs.Builder.ex(60));
            String syncValue = sync.get(key);
            System.out.println("sync: " + syncValue);

            CompletionStage<String> asyncResult = async.set(
                    key, "async", SetArgs.Builder.ex(60))
                .thenCompose(ignored -> async.get(key));

            // Wait at the main boundary so the example does not close the connection too early.
            String asyncValue = asyncResult.toCompletableFuture()
                .get(3, TimeUnit.SECONDS);
            System.out.println("async: " + asyncValue);

            Mono<String> reactiveResult = reactive.set(
                    key, "reactive", SetArgs.Builder.ex(60))
                .then(reactive.get(key));

            // block is used only at the boundary of this command-line program.
            String reactiveValue = reactiveResult.block(Duration.ofSeconds(3));
            System.out.println("reactive: " + reactiveValue);
        } finally {
            client.shutdown();
        }
    }
}
```

If no other client changes the key while running, the expected output is `sync`, `async`, and `reactive` in order. The program intentionally waits in `main` to keep resources alive until the example completes. It illustrates three calling styles, not a benchmark and not guidance to call `block()` inside a reactive request.

Do not create and destroy a `RedisClient` per request in a server application. Typically the client and shared resources are managed across the application lifecycle. Likewise, do not open a connection inside `try` and return a future or Mono outside so that `try` finishes before the asynchronous work completes.

## 7. Backpressure and Bounding In-Flight Work

### 7.1. Async Does Not Automatically Bound Futures

A loop firing millions of GETs without limits can create huge numbers of future, command, and buffer objects. Not blocking the caller does not mean the system is not accumulating work.

You can use bounded batches, semaphores, or an appropriate admission-control mechanism. When capacity is exhausted, decide where to wait, reject, or slow down. Do not create an unbounded queue to hide pressure.

Lettuce has options related to request queues and disconnected behavior; check your exact version and configuration. See [Lettuce Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/).

### 7.2. Reactive Provides Demand but Still Requires Concurrency Design

Example reading a list of keys with bounded active inner publishers:

```java
Flux<String> rows = Flux.fromIterable(keys)
    .flatMap(
        key -> reactive.get(key)
            .defaultIfEmpty("<missing>")
            .map(value -> key + "=" + value),
        16,
        8
    );
```

`keys` is an application collection; `reactive` is an already-obtained command interface. `16` limits the concurrency of inner publishers in this operator, and `8` is the prefetch parameter. These numbers are illustrative; measure against your workload. They are not a system-wide limit if many other requests, connections, or pipelines run concurrently.

`flatMap` can emit results in a different order than the input. If each publisher must run sequentially, look at `concatMap`. If you need to preserve result order while still running multiple inner publishers, look at `flatMapSequential`; preserving emission order does not make the inner side effects sequential. Specific semantics are in the [Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html).

Backpressure does not safely split a huge Redis response into infinitely small pieces. A command loading a large collection or payload still carries cost on the server, network, and client. Choose appropriate commands, data sizes, and pagination.

### 7.3. A Publisher from a Future May Already Be "Hot" Before Subscribe

```java
RedisFuture<String> alreadyStarted = async.get(key);
Mono<String> wrapped = Mono.fromCompletionStage(alreadyStarted);
```

The async command was already invoked before the Mono was created. Not subscribing to `wrapped` yet does not rewind that dispatch time.

To defer invoking the async API until subscription:

```java
Mono<String> deferred = Mono.defer(
    () -> Mono.fromCompletionStage(async.get(key))
);
```

This approach still requires understanding cancellation, timeouts, and retries across both layers. When the client's native reactive API is available, there is usually no need to wrap every command manually like this.

## 8. Multiple Subscriptions and Retries Can Execute a Command Multiple Times

Lettuce's regular command publishers are cold. Each subscription can execute a new command. Example on a test counter key:

```java
Mono<Long> increment = reactive.incr("demo:{api-styles}:counter");

Long first = increment.block(Duration.ofSeconds(3));
Long second = increment.block(Duration.ofSeconds(3));
```

The two `block` calls create two subscriptions, so the counter can increment twice. This is not a completed future being read twice. See the hot/cold section in [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

`retry` and `retryWhen` work by resubscribing upstream. For writes, that can mean resending the command. `cache()` can share a result according to the operator's semantics, but it is not a durable deduplication mechanism for business side effects across restarts.

| Command or Operation | What to Check Before Retrying |
|---|---|
| `GET` | Read value may have changed, but no extra write side effects |
| `SET` with same value | Must consider TTL, write conditions, and other writers |
| `INCR`, `LPUSH` | Re-execution can increment or append elements again |
| `XADD ... *` | Can create a new entry for the same business event |
| Scripts with side effects | Must know whether a marker or idempotency rule exists |

If the server executed the command but the response was lost, a timeout does not tell you for sure that the command did not run. Keep a stable event ID or request ID when the contract requires deduplication. Client reconnect and delivery mechanics must also be evaluated; see [Lettuce Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

## 9. Timeouts, Cancellation, and Error Handling

### 9.1. There Are Multiple Different Deadlines

A system may have timeouts for the HTTP request, connection, Lettuce command, future wait, and reactive pipeline. Determine which deadline covers queue wait time and which acts only at a single layer.

```java
Mono<String> result = reactive.get(key)
    .timeout(Duration.ofMillis(500));
```

A Reactor timeout makes the pipeline signal an error per the operator's condition. It does not roll back Redis. Similarly, `future.cancel(...)` or subscriber cancellation does not guarantee the server stops a command it has already received.

If a request times out, the application must manage remaining resources and late-arriving results. Do not infer from the caller abandoning its wait that a write operation had no effect.

### 9.2. Distinguishing Missing Data from Errors

A cache miss is a valid result of GET. Network loss, timeouts, ACL errors, or `WRONGTYPE` are different errors. Returning the same empty string for everything can cause the system to misinterpret data and generate heavy load on the fallback source.

```java
Mono<String> result = reactive.get(key)
    .switchIfEmpty(Mono.just("<missing>"));
```

The snippet above only handles empty completion. Errors still propagate downstream. If using `onErrorResume`, select error types and fallback policies deliberately, accompanied by observability and load limits.

Reactive errors are terminal signals for the upstream branch. `onErrorResume` substitutes another source; it does not make the failed source resume from the exact point where it stopped. See [Reactor error handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html).

### 9.3. Propagating Errors to Where Responsibility Lies

With async, return the `CompletionStage` to the caller and observe exceptional completions. With reactive, return the publisher with errors properly propagated. If using manual subscribe at a boundary, include an `onError` handler.

`doOnError` only observes errors; it does not turn an error into a success. Likewise, logging and dropping a future does not create a retry mechanism or completion confirmation.

## 10. Combining Blocking and Reactive Sources Explicitly

Wrong approach regarding execution timing:

```java
Mono<String> wrong = Mono.just(sync.get(key));
```

`sync.get(key)` already ran and blocked before `Mono.just` received the value. If the result is `null`, constructing the Mono this way is also not an appropriate way to represent a cache miss. Appending `subscribeOn` afterward does not undo the call that already happened.

If you must wrap an existing blocking source:

```java
Mono<String> adapted = Mono.fromCallable(() -> sync.get(key))
    .subscribeOn(Schedulers.boundedElastic());
```

The call is deferred until subscription and shifted to a scheduler suitable for blocking. If the callable returns `null`, the Mono completes empty. This pattern is guided in the [Reactor FAQ on blocking calls](https://projectreactor.io/docs/core/release/reference/faq.html).

Wrapping does not make a blocking protocol truly non-blocking: a worker still waits. Bounded schedulers must also be factored into the load budget. When Lettuce's reactive API is available, using it directly usually avoids an unnecessary waiting worker layer.

For CPU-heavy processing after Redis, pick an appropriate executor or scheduler and bound load. Do not shift every small `map` to another pool out of habit, because thread switching itself has overhead.

## 11. Choosing an API Style for Your Application

| Context | Selection Direction |
|---|---|
| CLI, admin operations, simple imperative flow | Sync is usually clear; set timeouts and manage resources |
| Application already using `CompletionStage` for dependencies | Async helps compose without converting everything to Reactor |
| Reactive server with end-to-end non-blocking processing | Reactive helps connect results, errors, demand, and cancellation |
| Batch of many independent commands | Compare bulk commands, pipelining, and bounded concurrency |
| Dependency only exposes a blocking API | Keep imperative or wrap at the boundary with an appropriate executor |
| Business flow needing transactions or atomic operations | Pick the right Redis mechanism; changing API style alone does not solve it |

Do not pick reactive just because the name sounds modern. Learning curve, debugging, tracing, and operational costs must be commensurate with the need. Conversely, do not insert `block()` in the middle of a reactive request just to keep an imperative style for one small function.

Multiple API styles can be used across different boundaries if ownership and semantics are clear. What matters is not dropping completion signals, not waiting on the event loop, and not spawning unbounded work.

## 12. Observability and Practice

### 12.1. Measure the Right Milestones

Measure from when the application requests the work until the stage or publisher completes, not just the time it takes the async method to return. Returning a future very quickly does not prove GET finished fast.

Metrics should include:

- End-to-end latency, timeouts, and errors by command type.
- In-flight request count and queue depth in client/executors.
- Callback processing time and event loop lag.
- Reconnects, retries, and write execution counts.
- Throughput, payload sizes, and resource utilization.

A steady-state estimate is `average in-flight ≈ completion rate × average completion time`. For example, a hypothetical 5,000 commands/second at 4 ms average corresponds to roughly 20 average in-flight commands. This is not a recommended concurrency limit: bursts, latency tail distribution, and target resources still need to be measured.

### 12.2. Hands-On Exercises

On a test namespace:

1. Run the same GET with all three API styles, testing both an existing key and a missing key. Note `null` versus empty completion.
2. Build a reactive SET without subscribing yet. Check the key from another connection, then subscribe and check again.
3. Use one Mono INCR with two subscriptions to observe repeated execution.
4. Compare a `SET -> GET` chain with two independent GETs; explain why `thenCompose` or `thenCombine` is used.
5. Read a list of keys with bounded concurrency. Test out-of-order results and choose the right operator.
6. Simulate a connection failure to see how cache miss differs from error. Verify that errors propagate to the caller.
7. Try closing the connection before a future or publisher completes in a separate program to recognize lifecycle errors.
8. Evaluate a retry of INCR or XADD when the send outcome is uncertain; describe how to design idempotency instead of merely increasing retry counts.

The key takeaway is: API style governs how the application coordinates time and resources; atomicity, durability, ordering, and deduplication of side effects must still be designed around Redis commands and business contracts.