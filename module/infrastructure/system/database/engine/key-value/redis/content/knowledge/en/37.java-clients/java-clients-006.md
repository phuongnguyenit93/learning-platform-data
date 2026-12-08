# Configuring Timeouts, Retries, and Handling Unknown Outcomes

## Objectives and Scenario

In the **Java and Clients** chapter, this lesson focuses on how a Java application bounds the time spent waiting on Redis, retries safely under control, and handles cases where it is uncertain whether a write operation actually happened.

Opening scenario:

```text
Java sends INCR inventory:reserved
Redis executes the counter increment
The response is lost on the return path
Java receives a timeout
Java retries INCR
The counter increments a second time
```

Timeouts protect the application's wait budget, but they are not proof that Redis did not execute the command. Retries help recover from transient errors, yet they can also duplicate side effects and overload the system.

After this lesson, you can:

- Distinguish connection timeout, command timeout, result-wait timeout, and end-to-end deadline.
- Configure a Java client with clear bounds and understand the scope of each parameter.
- Choose which operations are eligible for retry, cap attempt counts, and set backoff and total budgets.
- Represent the `UNKNOWN` outcome and design request IDs for reconciliation.
- Design fault tests and observability to tune configuration based on evidence.

Client examples use Java 17 or higher and **Lettuce 7.9.0.RELEASE**. This is an illustrative API baseline, not a requirement to upgrade every project to that version. For other clients or frameworks, check the exact parameters and units; the same name "timeout" does not guarantee the same scope.

## 1. Four States to Distinguish

Do not rely on a single boolean `success` for every outcome.

| State | Meaning | Example |
|---|---|---|
| Confirmed success | Response matches the command contract | Receiving the new number from INCR |
| No data or condition not met | Valid command outcome | GET on missing key; SET NX did not create because key already exists |
| Confirmed failure | Evidence that the intended operation was not applied | Rejected before dispatch; invalid single-command arguments |
| Unknown | Insufficient evidence to conclude whether side effect occurred | Lost response after sending a write operation |

Classification must be based on stage and semantics. An exception does not automatically mean "no side effect." An error inside a script or a group of operations can even occur after earlier steps already wrote data.

```mermaid
flowchart TD
    A[Send Redis operation] --> B{Confirmed result?}
    B -->|Yes| C{Result per contract?}
    C --> D[Success or conditional outcome]
    B -->|No| E{Proven not dispatched or not applied?}
    E -->|Yes| F[Confirmed failure]
    E -->|No| G[UNKNOWN]
    G --> H[Look up result by requestId or retry safely]
```

UNKNOWN is a state of knowledge on the application side. It does not say Redis is "half-running" an atomic command; the command may have completed fully while the caller never received confirmation.

## 2. A Request Has Multiple Waiting Phases

```text
request enters application
    -> wait for executor or concurrency limit
    -> wait to borrow connection if using a pool
    -> DNS / TCP / TLS / auth / connection activation
    -> command queuing in client
    -> send and wait for Redis processing
    -> receive, decode, and complete future
    -> callbacks and business processing
    -> return response
```

Not every request opens a new connection. With a long-lived client, many requests reuse an existing connection. However, setup phases reappear on startup or during reconnects.

| Limit | What Does It Typically Protect? | What Does It Not Automatically Protect? |
|---|---|---|
| Pool/executor wait | Time waiting for local resources | Command execution time after acquiring the resource |
| TCP connect timeout | Establishing the socket connection | The entire request and all DNS/TLS phases across all libraries |
| Command timeout | Command completion per client mechanics | Side effects already executed on the server |
| `Future.get(timeout)` | Time caller waits on the future at that call site | Guaranteed cancellation or rollback of the command |
| Reactive timeout | Time or signals within the wrapped pipeline | A transaction rollback on Redis |
| Request deadline | End-to-end budget of a business operation | Automatic propagation into every library unless the app does it |
| Blocking command timeout | How long Redis waits for the command condition | Overall limit for the entire Java request |

Exact stages depend on the client, transport, and configuration. Specify "500 ms from where to where" rather than just writing "timeout 500."

### Units Can Also Differ

`BLPOP` takes a timeout in seconds; `XREAD ... BLOCK` uses milliseconds. Java has `Duration`, `TimeUnit`, and APIs accepting integers with their own units. A value that is right in one place can be off by a factor of a thousand when copied elsewhere. See [BLPOP](https://redis.io/docs/latest/commands/blpop/).

## 3. Dividing the Time Budget from the Outside In

### 3.1. End-to-End Deadline

Suppose an API has an 800 ms budget. Within it are authentication, database reads, Redis, and response construction. Do not let each dependency consume the full 800 ms and then add retries on top.

A conceptual coordination formula:

```text
remaining = deadline - current time
attempt_timeout = min(per-attempt limit, remaining - response margin)
```

If remaining budget is insufficient for a useful attempt, do not start another one. Backoff also consumes budget. Deadlines should be measured with an in-process monotonic clock, such as `System.nanoTime()`, to measure elapsed intervals rather than relying on wall-clock time that can be adjusted.

### 3.2. Retries Must Not Create a Fresh Deadline

Wrong budgeting approach:

```text
request has 800 ms limit
attempt 1 uses 500 ms
wait 200 ms
attempt 2 gets another 500 ms
```

The total can already exceed the request's limit, not counting other overhead. Each attempt must use the remaining budget of the same operation, not restart the end-to-end clock.

### 3.3. Shorter Timeouts Are Not Always Better

Timeouts that are too short can generate many unknown outcomes, reconnects, and retries, increasing load. Timeouts that are too long hold onto resources and lengthen user wait times.

Examine latency distributions, tail latencies, request goals, recovery times, and load levels. Do not take a single number from a local environment as a universal operational configuration for all commands and all services.

## 4. Configuring Lettuce with Clear Meaning

### 4.1. A Scoped Example

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>io.lettuce</groupId>
    <artifactId>lettuce-core</artifactId>
    <version>7.9.0.RELEASE</version>
</dependency>
```

Configuration example for a group of regular commands expecting short responses, not shared with blocking workers:

```java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.TimeoutOptions;
import io.lettuce.core.api.StatefulRedisConnection;

import java.time.Duration;

public final class TimeoutConfigurationDemo {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
            .withTimeout(Duration.ofMillis(300))
            .build();

        RedisClient client = RedisClient.create(uri);
        client.setOptions(ClientOptions.builder()
            .socketOptions(SocketOptions.builder()
                .connectTimeout(Duration.ofMillis(500))
                .build())
            .timeoutOptions(TimeoutOptions.enabled(Duration.ofMillis(300)))
            .requestQueueSize(256)
            .disconnectedBehavior(ClientOptions.DisconnectedBehavior.REJECT_COMMANDS)
            .autoReconnect(true)
            .build());

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            String value = connection.sync().get("demo:{timeouts}:name");
            System.out.println(value == null ? "<missing>" : value);
        } finally {
            client.shutdown();
        }
    }
}
```

The numbers 300 ms, 500 ms, and 256 are only for illustration. This is a learning program on unauthenticated local Redis; real systems must configure addresses, TLS, permissions, and secrets appropriate to the environment.

### 4.2. Reading Each Option

- `RedisURI.withTimeout` provides a default timeout per client/connection mechanics, which the sync API uses when awaiting commands.
- `SocketOptions.connectTimeout` bounds the transport TCP setup phase, not the whole request budget.
- `TimeoutOptions.enabled(Duration)` enables command expiration with a fixed duration, including asynchronous APIs within the scope described by the library.
- `requestQueueSize` bounds the connection's request queue. When full, the application must handle rejection rather than assuming internal enqueueing always succeeds.
- `REJECT_COMMANDS` chooses to reject new commands while the connection is in a disconnected state per client policy.
- `autoReconnect(true)` enables connection recovery, while requiring understanding of queuing and command replay behavior.

Reference sources: [Lettuce Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/), [TimeoutOptions](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/TimeoutOptions.java), and [SocketOptions](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/SocketOptions.java).

Lettuce documents that command timeout starts when the command is dispatched to the transport or queued while the connection is inactive. It does not automatically cover every wait before the application calls the client, such as waiting for a task in an executor.

### 4.3. Options Must Be Set Before Connecting

Connections inherit options at creation time. Changing options on the client does not automatically update already-existing connections. Therefore, apply configuration during controlled initialization. See [Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/).

In a server application, the client typically lives for the application lifecycle, not created per GET. If using a framework or pool, determine which component actually creates connections and configure that component. Simply declaring a bean or property that the real connection never uses provides no protection.

### 4.4. Reconnect Does Not Equal Business Retry

Rejecting new commands while disconnected does not retract a command already sent. Auto reconnect can involve re-sending incomplete commands per client policy. This is a different layer from retries performed by the application or framework.

Lettuce has mechanisms such as replay filters in supported versions to control replay. Do not treat filtering a command type as proof that an earlier command never ran. Read the exact API and evaluate the impact per command group; see [Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

## 5. Caller Timeout Is Not Server Timeout

### 5.1. `Future.get` Only Bounds One Wait

```java
RedisFuture<Long> future = connection.async()
    .incr("demo:{timeouts}:counter");

Long value = future.get(200, TimeUnit.MILLISECONDS);
```

If `get` throws `TimeoutException`, the caller waited past that limit. You cannot conclude Redis did not increment the counter. The command may still be in flight, already executed, or its response not yet processed.

`Future.get(timeout)` and `cancel` have their own Java contract; they are not a Redis rollback protocol. See [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html).

### 5.2. `orTimeout` and Cancellation Do Not Reverse Side Effects Either

```java
future.toCompletableFuture()
    .orTimeout(200, TimeUnit.MILLISECONDS);
```

`orTimeout` causes the corresponding future to complete exceptionally if not yet done per API rules. `CompletableFuture.cancel` is also a form of exceptional completion, with no power to automatically undo a change on a remote system. See [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

Closing a connection after a timeout also does not prove an already-sent operation did not execute. Doing so may even affect other requests on a shared connection.

### 5.3. Blocking Command Timeouts Must Be Configured Separately

If `BLPOP` is allowed to wait 5 seconds while the Java command timeout is 300 ms, the client may expire before Redis finishes its valid wait period. The worker will continuously hit timeouts even when the queue is legitimately empty.

Separate connections or configuration groups for blocking commands; coordinate server-side wait, client timeout, shutdown, and recovery time. A long worker timeout is no reason to raise the timeout of every cache read request.

## 6. Retrying by Operation Type and Error Type

### 6.1. Two Questions Before Every Retry

1. Is the error likely transient, and can a new attempt plausibly improve the outcome?
2. If the previous attempt already executed, is running another attempt still valid for business logic?

Both must be evaluated. A network error may be transient, yet retrying `INCR` still corrupts data if the previous attempt already ran.

| Case | Handling Direction |
|---|---|
| GET timeout due to transient error | May retry with bounds if budget and load allow |
| Invalid credentials or missing permissions | Fix config/permissions; fast retries rarely help |
| `WRONGTYPE`, bad syntax, or invalid input data | Fix data/code bug; do not retry blindly |
| Client queue full | Shed load or reject; immediate retry can fill it further |
| `MOVED`/`ASK` with Cluster | Let the cluster-aware client handle per config; count redirections too |
| `NOSCRIPT` from `EVALSHA` | May have a script load/run path; do not treat every script error as `NOSCRIPT` |
| Lost response on a write operation | Hold `UNKNOWN` until evidence or a safe retry path exists |
| Caller canceled or thread interrupted | Respect stopping; do not spawn a new retry chain |

Do not use `catch (Exception) -> retry` for every case. For exceptions wrapped in `ExecutionException` or `CompletionException`, classify the root cause intentionally; a connection wrapper may hide a configuration error that should not be repeated.

### 6.2. Safety Levels of Different Write Operations

| Operation | Risk When Retrying After an Unknown Outcome |
|---|---|
| `INCR`, `HINCRBY` | May increment twice |
| `LPUSH`, `RPUSH` | May append duplicate elements |
| `XADD ... *` | May create two entries for the same event |
| `SET` same value | May overwrite a newer writer or reset TTL |
| `SET NX` to acquire a lock | A subsequent result does not itself tell who created the lock previously |
| `DEL` | May delete a new value created after the first deletion |
| Script | Must examine all side effects and idempotency mechanisms |

Do not just ask whether a command is mathematically idempotent. Consider timing, TTL, and concurrent writers. For instance, resetting TTL on every retry can extend lifetime beyond the original requirement; expiration semantics are described at [EXPIRE](https://redis.io/docs/latest/commands/expire/).

## 7. Retry Budget, Backoff, and Jitter

### 7.1. Bounding Attempt Count and Total Time

A policy should state explicitly:

```text
maxAttempts: does it include the initial attempt or only retries?
perAttemptTimeout: how long, measured from what starting point?
totalDeadline: how much total time does the whole operation have?
retryableErrors: which error types are allowed?
retryableOperations: which operations are allowed?
backoff: how long to wait between attempts?
jitter: how are retry times spread out?
```

State clearly "3 attempts total" or "2 retries after the initial attempt." This small difference can multiply load when multiple layers retry together.

### 7.2. Backoff Reduces Concentrated Error Loops

A form of bounded exponential backoff:

```text
baseDelay(n) = min(maxDelay, initialDelay × 2^n)
actualDelay  = a value spread out per jitter policy
```

Jitter prevents multiple instances from retrying simultaneously at the exact same instant. It does not add capacity to Redis; combine it with concurrency limits and mechanisms to stop intake when dependencies are unhealthy.

If the client queue is already full, retrying immediately usually just adds more pending tasks. If all of Redis is disrupted, a flood of retrying requests can cause a storm when connectivity returns.

### 7.3. Avoid Multiplying Retries Across Layers

Suppose the user's HTTP client retries three times, the service retries Redis three times, and the client also replays commands on reconnect. The total number of times a side effect can execute is no longer three.

Pick one owner for business retries and document the other mechanisms. Circuit breakers can halt calls during certain periods, bulkheads bound resources, and rate limits reduce intake; none of them automatically deduplicates a write operation that already ran.

## 8. Reactive Retry Example for GET Only

The example below is a read function using the Lettuce reactive API and Reactor. Use Reactor dependencies compatible with your project's client/BOM. The numbers only illustrate structure: per-attempt timeout, bounded backoff, error filtering, and overall chain timeout.

```java
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class BoundedRedisRead {
    private final RedisReactiveCommands<String, String> commands;

    public BoundedRedisRead(RedisReactiveCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return Mono.defer(() -> commands.get(key))
            .timeout(Duration.ofMillis(250))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(40))
                .maxBackoff(Duration.ofMillis(120))
                .jitter(0.5)
                .filter(BoundedRedisRead::isRetryableReadFailure)
                .onRetryExhaustedThrow((spec, signal) -> signal.failure()))
            .timeout(Duration.ofMillis(800));
    }

    private static boolean isRetryableReadFailure(Throwable error) {
        return error instanceof RedisCommandTimeoutException
            || error instanceof TimeoutException;
    }
}
```

Meaning:

- `defer` creates an invocation per subscription.
- The 250 ms timeout precedes retry, so it applies to each upstream subscription attempt.
- `Retry.backoff(2, ...)` allows at most two retries after the first attempt, not two attempts total.
- The filter illustrates allowing only two read timeout exception types; it does not automatically retry all connection exceptions.
- The outer 800 ms timeout caps the entire chain including attempts and backoff waits.
- A GET on a missing key still completes empty; that is not an error to retry.

Retry semantics are described in [Reactor Retry](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html). In a real application, the request's remaining deadline should be passed in instead of an independent constant. If the outer budget is shorter, never assume the function always has a full 800 ms.

Do not copy this policy to `INCR` or `XADD` merely by changing the method name. Reactive retry resubscribes and can send a new command. Also never use `Thread.sleep` inside a Netty callback to implement backoff; use scheduling mechanisms suited to the async/reactive model.

## 9. Designing an `UNKNOWN` Handling Path for Writes

### 9.1. Request IDs Must Be Stable

When the same business intent is retried, keep the same request ID:

```text
requestId = reserve-order-42-attempt-business-1
operation = transition reservation state of order-42
payloadHash = hash per defined canonicalization rule
```

This ID differs from a network call sequence number. If every timeout generates a new request ID, the deduplication mechanism will treat it as a brand-new request.

Scope usually includes operation/handler type and request ID. Two independent business actions should not accidentally share a global marker that blocks each other.

### 9.2. Store Both the Result or Completion Proof

A design might store:

```text
requestId
payloadHash
status: pending / completed / confirmed failed
accepted result
business version
timestamp and retention period
```

After a timeout, the application looks up the result by request ID from an authoritative store. If already completed and the payload matches, return the stored result. If no proof exists yet, you may still have to hold `UNKNOWN`: "not seeing the marker" on a lagging replica does not prove the operation did not run.

Same request ID with a different payload is a contract conflict, not a valid duplicate to ignore silently.

### 9.3. Markers and Side Effects Must Be Combined Properly

If all data lives in Redis, you can design a script or Function to check the request ID, verify conditions, update data, and save the result within an appropriate atomic scope. Follow key/slot constraints in cluster and keep scripts short.

Atomic execution prevents other clients from interleaving, but does not mean every script error rolls back prior writes. Check data types, inputs, and error paths. See [Redis Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/).

If the side effect lives in a relational database, the inbox and business change may need to share a transaction in that database. If the side effect is an HTTP call, an idempotency key or reconciliation mechanism on the receiving system is needed. A standalone Redis marker does not automatically form a transaction with an external database or API.

### 9.4. Unsafe Ways to Handle `UNKNOWN`

| Approach | Problem |
|---|---|
| On timeout return "definitely failed" | Caller may retry and cause duplicate side effects |
| On timeout return success to avoid retries | May report an effect that never happened |
| Write marker first, then apply effect separately | Crash between the two steps can lose the effect |
| Apply effect first, write marker separately afterward | Crash can cause the next attempt to repeat the effect |
| Read current value and guess whether the request ran | Other writers or lagging replicas lead to wrong conclusions |
| Use an arbitrary marker TTL | Old requests can reappear after the marker expires |

A business API can return an operation ID for the caller to query status. Only report "accepted for further processing" once the system has durably persisted that responsibility; an entry in JVM memory rarely meets that contract.

## 10. Durability, Replication, and `WAIT` Are Not Rollback

Receiving a command result differs from meeting all post-failure durability requirements. Evaluate RDB/AOF, replication, failover, and recovery against the data contract.

`WAIT` can wait for a number of replicas to acknowledge prior writes on the connection. If the desired number of acknowledgments is not reached when the timeout expires, prior write operations are not automatically undone. `WAIT` also does not turn Redis into a strongly consistent system across all failover scenarios. See [WAIT](https://redis.io/docs/latest/commands/wait/).

Consequently, a `write -> WAIT timeout -> unconditionally write again` flow can duplicate side effects. Distinguish:

- Was the operation executed on the primary?
- Were enough replication acknowledgments received as required?
- Does the effect still exist after a specific failure?

These are distinct questions. Failing to achieve one acknowledgment level does not prove the previous step never occurred.

## 11. Diagnose Before Raising Timeouts

A command timeout can originate from many places:

| Cause Group | What to Check |
|---|---|
| Busy Redis or large command | Command duration, payload, hot keys, and concurrent workloads |
| Network or connectivity | RTT, packet loss, resets, TLS, DNS, and reconnects |
| Overloaded client | Command queue, in-flight count, executor, GC, and heap |
| Blocked event loop | Blocking callbacks, decoding, or heavy work on I/O threads |
| Exhausted pool | Borrow time, long-held connections, or leaks |
| Blocking commands sharing config | Valid server wait time versus client deadline |
| Too many retry layers | Actual send count per business request |

Increasing timeouts may reduce exception counts while lengthening resource hold times, hiding a bottleneck, and growing queues. Measure before adjusting.

Application metrics should include:

- Total deadline and remaining time at the start of each attempt.
- Resource wait time, command latency, and callback duration.
- Attempt count and retry reason by operation type.
- `UNKNOWN` count, reconciliation duration, and verified outcome count.
- Queue depth, in-flight count, queue rejections, and reconnects.
- Duplicates prevented along with request ID/payload conflicts.

Logs should contain request ID, command type, attempt count, deadline, and error category. Do not log passwords, tokens, or full sensitive payloads just to debug timeouts. Distinguish reads, writes, and operations with reconciliation paths.

## 12. Hands-On Practice with Controlled Faults

Run only in authorized test environments; never try to induce timeouts with heavy commands on shared Redis.

### Experiment A: Caller Times Out While Command May Complete

Send a write operation on a test namespace and induce a delayed or dropped client return path with a suitable network simulation tool. Observe the exception in Java and then reconcile state from another connection.

Goal: prove caller timeout does not equal "no side effect." Do not just count exceptions.

### Experiment B: Retrying an Increment

Use a dedicated counter, request identifier, and record actual send counts. Compare unconditional retries against a design storing outcome evidence by request ID. After each failure, inspect business state rather than just future values.

Goal: a business intent attempted multiple times still produces only one accepted effect per contract.

### Experiment C: Redis Unavailable

Compare queuing while disconnected against rejecting new commands, within test config limits. Observe heap, queue rejections, request duration, and burst load on recovery.

Goal: understand the trade-off between waiting for recovery and protecting resources. A client-side queue is not a durable work store across JVM restarts.

### Experiment D: Blocking Worker Timeout

Use an empty queue with a valid Redis wait longer than the command timeout config and observe the error. Then create a separate configuration suited for the worker and its shutdown path.

Goal: never apply one blanket timeout across every operation type.

### Configuration Profile to Complete

```text
Operation group:
End-to-end deadline:
Connect / command / caller-wait timeouts:
Queue and in-flight limits:
Max attempts, whether initial attempt is included:
Retryable errors and operations:
Backoff and jitter:
Who owns business retries:
How UNKNOWN is handled:
Where results are stored by requestId and retention time:
Alert metrics and fault tests performed:
```

Good configuration clarifies both waiting time and correctness of side effects. When the network only tells you "no response received yet," the application needs a contract to reconcile or retry safely, instead of turning missing evidence into a false conclusion.