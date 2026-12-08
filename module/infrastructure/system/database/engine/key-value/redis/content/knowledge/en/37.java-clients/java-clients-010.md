# Recording Metrics, Tracing, and Closing Resources Properly

## 1. Observe Enough to Understand Failures and Close Cleanly to Keep Accountability

A Java request takes 500 milliseconds on a cache read path, yet Redis reports tiny command execution times. A service received a shutdown signal, yet Netty threads remain alive in the JVM. A worker disappears after a message was already ACKed before writing its result. These situations cannot be explained simply by saying "Redis is still connected."

This lesson connects three concerns:

- **Metrics:** how much work is the system doing, how long does it take, and how are errors trending?
- **Tracing:** which Redis operations did a specific request pass through, and where did the time go?
- **Resource lifecycle:** who owns clients, connections, pools, subscriptions, and executors; when stopping, in what order are they closed?

Good observability separates issues in the application, client, network, and Redis. Proper resource closing ensures observations reflect a controlled shutdown rather than an interrupted pile of commands with unclear ownership.

## 2. Measuring Across Multiple Time Boundaries

A business operation involving Redis can include:

```text
receive request
  → wait for executor or in-flight limit
  → wait to borrow/create connection if pooled
  → encode/serialize
  → send command, wait on Redis, and receive response
  → decode/deserialize
  → apply result, fallback, or retry
  → return business result
```

Not every library measures this entire chain in a single command timer. Before comparing two metrics, know where each starts and stops.

| Boundary | Question Answered |
| --- | --- |
| Business time using Redis | How long must the caller wait for a usable result? |
| Pool wait | Are connections scarce or held too long? |
| Driver command latency | How long does a command take from the driver's perspective per recorder semantics? |
| Encode/decode | Are CPU and allocations for data formatting significant? |
| Redis-side execution time | Is the server busy with resource-heavy commands? |
| Retry/fallback | Does latency come from multiple attempts or fallback sources? |

Illustrative breakdown for one request:

```text
pool wait               180 ms
command path              8 ms
decode                    2 ms
fallback to database    260 ms
remaining processing     10 ms
```

A ~8 ms command timer does not contradict that the request took ~460 ms. Do not add timers mechanically when tasks run in parallel or timers nest; use traces and boundary definitions to explain.

To measure intervals inside the JVM, use a monotonic clock such as `System.nanoTime()` or library timers. Do not use wall-clock differences, which are subject to clock adjustments, as accurate duration measurements.

## 3. Baseline Metric Set for a Redis Client

| Group | Measurements to Consider | What to Interpret |
| --- | --- | --- |
| Traffic | Operations and commands per second | One business action can involve multiple commands/retries |
| Outcomes | Success, error, timeout, rejection, cancellation | A cache miss is not itself an infrastructure error |
| Latency | p50, p95, p99, histograms by operation | Never look only at averages |
| Resources | Active/idle connections, pool wait, in-flight, queues | Where queues form before Redis |
| Recovery | Reconnects, redirects, topology refreshes | Distinguish a single event from sustained errors |
| Data | Cache hits/misses, request/response sizes | Hit rate must be measured at the right cache layer |
| Lifecycle | Drain duration, close duration, remaining work count | Did shutdown finish within budget? |

Driver, framework, and agent metric names vary by version. Names in this lesson prefixed with `app.*` are examples of application-defined metrics, not names built into every Redis client.

Count errors separately across bounded categories such as `timeout`, `connection`, `permission`, `data`, `capacity`, and `other`. Do not put full exception messages in labels, as messages often contain per-request details.

A read finding no key is a cache miss if the application defines that path as a cache. A `GET` timeout is lack of a reliable read result, not proof the key does not exist. Merging both cases can make dashboards look like hit rate dropped when Redis is actually disconnected.

## 4. Cardinality Determines Observability Cost

Every combination of metric name and labels can create a time series. Using raw keys or `userId` as a label causes series count to grow with user data.

| Usually Bounded Labels | Labels to Avoid in Regular Metrics |
| --- | --- |
| Command type: `GET`, `SET`, `HGET` | Full Redis keys |
| Data group: `profile`, `session` | `userId`, `orderId`, `sessionId` |
| Outcome: `hit`, `miss`, `error` | Trace ID or request ID |
| Environment, service, client role | Payload contents, URIs with credentials |
| Endpoints under bounded policy | Constantly changing local ports unless needed |

Hashing a key into another string does not reduce cardinality: a million keys can still yield a million hashes. To group, use normalized key types/namespaces such as `profile`, instead of per-record identifiers.

Per-node endpoints help diagnose Cluster, yet must account for created/removed nodes, ephemeral addresses, and meter retention. Do not enable per-connection breakdowns just because an option exists without a matching need and data budget.

Traces/logs can hold correlation IDs under their own policies; that is not a reason to attach them as tags on every timer. To link metrics to traces, use mechanisms like exemplars if supported, instead of creating time series per trace ID.

## 5. Histograms and Percentiles Must Be Aggregated Properly

You cannot average one instance's p99 with another instance's p99 to obtain service-wide p99. Pre-computed per-group percentiles are not additive like total counts or total durations.

If the backend supports it, use histograms with suitable buckets to aggregate by service/command and then compute percentiles. Place buckets around SLOs and meaningful latency ranges; enabling too many buckets across too many labels also raises costs. Micrometer explains histograms versus client-side percentiles at [Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

Set alerts over windows with enough samples. A p99 from a handful of requests fluctuates wildly. Also monitor error rates and in-flight counts: when the server hangs, measuring only completed commands can miss commands still stuck waiting.

## 6. Lettuce Example Recording Command Latency to Micrometer

Lettuce integrates with Micrometer to record latency. Two timers noted in documentation are `lettuce.command.firstresponse` and `lettuce.command.completion`, with dimensions such as command and remote endpoint. They measure at the driver layer, not the whole cache business flow. See [Lettuce Observability](https://redis.github.io/lettuce/advanced-usage/observability/).

The Java 17 example below uses `SimpleMeterRegistry` for in-memory illustration. It does not export metrics to Prometheus or an external collector yet. Use Lettuce and Micrometer dependencies compatible with your project's version set.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.metrics.MicrometerCommandLatencyRecorder;
import io.lettuce.core.metrics.MicrometerOptions;
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.resource.DefaultClientResources;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.TimeUnit;

public final class LettuceMetricsDemo {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        MicrometerOptions options = MicrometerOptions.builder()
            .localDistinction(false)
            .build();

        ClientResources resources = DefaultClientResources.builder()
            .commandLatencyRecorder(
                new MicrometerCommandLatencyRecorder(registry, options)
            )
            .build();

        RedisClient client = RedisClient.create(resources, RedisURI.create(uri));
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            connection.sync().set(
                "demo:observability:status", "ready", SetArgs.Builder.ex(30)
            );
            connection.sync().get("demo:observability:status");

            registry.getMeters().forEach(meter ->
                System.out.println(meter.getId().getName())
            );
        } finally {
            try {
                client.shutdown(0, 5, TimeUnit.SECONDS);
            } finally {
                try {
                    resources.shutdown(0, 5, TimeUnit.SECONDS)
                        .get(6, TimeUnit.SECONDS);
                } finally {
                    registry.close();
                }
            }
        }
    }
}
```

The main points are supplying the recorder via `ClientResources` before opening connections, and shutting down program-created resources after the client. Timeout numbers are demo parameters, not standard shutdown budgets for every service.

In real applications, the registry is usually managed by the framework. In that case, do not close the registry inside a DAO or Redis adapter. Likewise, do not use the demo's per-call client open/close pattern; clients and resources typically live long.

If enabling histograms or tracing in another configuration, verify which meters/spans actually appear and their aggregation rules. Avoid adding two timers at two different layers as if they were two independent request populations.

## 7. Measuring Business Operations Outside the Driver

An adapter layer can record its own timer for profile lookups. With Jedis or an equivalent synchronous call:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import redis.clients.jedis.RedisClient;

import java.util.Map;

final class ProfileLookup {
    private final RedisClient client;
    private final Map<String, Timer> timers;

    ProfileLookup(RedisClient client, MeterRegistry registry) {
        this.client = client;
        this.timers = Map.of(
            "hit", timer(registry, "hit"),
            "miss", timer(registry, "miss"),
            "error", timer(registry, "error")
        );
    }

    String get(String key) {
        Timer.Sample sample = Timer.start();
        String outcome = "error";
        try {
            String value = client.get(key);
            outcome = value == null ? "miss" : "hit";
            return value;
        } finally {
            sample.stop(timers.get(outcome));
        }
    }

    private static Timer timer(MeterRegistry registry, String outcome) {
        return Timer.builder("app.redis.profile.lookup")
            .tag("outcome", outcome)
            .register(registry);
    }
}
```

This example targets the Jedis API with the new `RedisClient` from 7.2 onward. The client is passed in, so the adapter **borrows usage rights** and does not own closing the client.

The timer wraps the `client.get()` call in the adapter, which may include internal client resource wait depending on client mechanics. It does not yet include deserialization or database fallback if those sit outside this method. To measure the full operation, place boundaries around the exact parts you intend to include.

The tag has only three fixed values. The example lets exceptions propagate while recording outcome `error`; it does not turn errors into `null`. In production, you can split errors into bounded groups while keeping traces/logs for specific root causes.

A success metric here means a read result was returned, not that the profile is fresh or passes all business constraints. If schema/revision validation is needed, add that step and define outcomes according to the exact boundary.

## 8. With Async, Stop the Timer When Work Completes

Measuring like this only measures future creation time:

```java
long started = System.nanoTime();
var future = connection.async().get(key);
long elapsed = System.nanoTime() - started;
```

`elapsed` can be tiny while the command is still awaiting a response. With `CompletionStage`, attach recording to completion:

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

CompletionStage<String> getMeasured(String key) {
    long started = System.nanoTime();
    try {
        return connection.async().get(key).whenComplete((value, error) -> {
            String outcome = error != null ? "error"
                : value == null ? "miss" : "hit";
            timers.get(outcome).record(
                System.nanoTime() - started, TimeUnit.NANOSECONDS
            );
        });
    } catch (RuntimeException dispatchError) {
        timers.get("error").record(
            System.nanoTime() - started, TimeUnit.NANOSECONDS
        );
        throw dispatchError;
    }
}
```

`connection` and `timers` are injected components, with a bounded outcome set like the previous example. The catch branch records errors occurring before a stage is created; the callback records the outcome of the created stage. Do not record a second time in a `finally` block of this method.

With reactive, start measuring at subscription time, not publisher creation time; stop on subscription complete/error/cancel. A publisher subscribed to twice can run two commands, so measurements must reflect those semantics.

Separate caller-observed time from driver command time. A caller may exceed its deadline or cancel waiting while an already-sent command can still be executed by Redis. Cancellation is not a rollback command on Redis and does not prove a write did not run.

Observability callbacks must be lightweight. Do not send synchronous network logs, parse large payloads, or block waiting on another Redis command inside callbacks/event loops just to record metrics. Telemetry systems also need their own bounded queues and budgets when the telemetry backend is slow.

## 9. Tracing Links Redis Operations to Specific Requests

A trace can show:

```text
HTTP GET /profiles/{id}
  └── loadProfile
      ├── Redis GET profile
      ├── DB SELECT on cache miss
      └── Redis SET cache on rebuild
```

Metrics show p99 rising; traces help reveal whether representative requests spend time in pool wait, sequential commands, fallback, or serialization. You do not need to put raw keys in span names to achieve that.

Choose a suitable instrumentation path:

| Integration Path | When Suitable | What to Check |
| --- | --- | --- |
| Native Lettuce tracing/Micrometer | Managing client resources yourself | Observation registry, bridges, and exporters |
| Framework auto-configuration | Spring Boot/Spring Data per supported versions | Beans actually use framework configuration and resources |
| OpenTelemetry Java agent | Wanting instrumentation for agent-supported libraries | Version matrix, config, context propagation, and duplicate instrumentation |
| Manual business spans | Needing clear cache/fallback boundaries | Parent/child spans and accurate end times |

The OpenTelemetry Java agent lists Jedis and Lettuce in its supported-libraries table. That does not mean every new API/version is already verified in your system; check the agent/client version matrix and inspect a real trace. See [OpenTelemetry: supported libraries](https://opentelemetry.io/docs/zero-code/java/agent/supported-libraries/).

### 9.1. Example Supplying Micrometer Tracing to Lettuce

```java
import io.lettuce.core.resource.ClientResources;
import io.lettuce.core.tracing.MicrometerTracing;
import io.micrometer.observation.ObservationRegistry;

// observationRegistry provided by platform with configured handlers/bridges/exporters.
ClientResources resources = ClientResources.builder()
    .tracing(new MicrometerTracing(observationRegistry, "profile-cache"))
    .build();
```

Creating an empty `ObservationRegistry` and attaching it to the client is not enough to make spans appear in the backend. You need the full pipeline of handlers, tracing bridges, sampling, and exporters per your stack. Spring Data Redis provides integration examples in [Observability](https://docs.spring.io/spring-data/redis/reference/observability.html).

If the Java agent, framework, and native configuration all emit spans for one command, traces can show duplicate spans or broken parent-child links. Pick clear instrumentation ownership boundaries and keep business spans separate when they represent distinct semantics.

### 9.2. Context Must Cross Thread Boundaries

Request context does not automatically appear inside every application-created executor. When crossing into `CompletableFuture`, task schedulers, or reactive pipelines, verify parent traces and log correlation propagate properly.

Never store the current span in a singleton field shared across requests. Never close an async span right after returning a future. Running a callback on another thread does not change the requirement that the span cover the actual duration of the observed operation.

## 10. Trace and Log Contents Are Also Data to Manage

A command such as `SET session:token ...` can carry sensitive data in keys, arguments, or values. Instrumentation options that record command arguments must be reviewed before enabling; some integrations capture more than expected.

Use meaningful, clearly scoped attributes:

```text
command = GET
key_space = profile
outcome = hit
client_role = request-path
```

Avoid logging full URIs, passwords, access tokens, payloads, or keys containing personal data. If a record-level trail is genuinely needed, use controlled mechanisms compliant with data policies and retention windows.

Connection logs should include endpoint, event type, timestamp, and normalized error code. A reconnect storm can generate massive log volume; limit detail verbosity and use counters to preserve aggregate visibility when every event cannot be logged.

Trace sampling reduces collection volume without replacing aggregate metrics. When you need to retain errored/slow requests, choose sampling policies suited to your tracing system; never assume every error has a trace if head-based sampling dropped it earlier.

## 11. Combining Evidence from Redis and Java

Read commands commonly useful during diagnostics:

```redis
INFO clients
INFO memory
INFO stats
INFO commandstats
SLOWLOG GET 10
LATENCY LATEST
```

Appropriate permissions and corresponding subsystem configurations are required. Never call diagnostic commands on every request or dump potentially sensitive raw data to public logs.

SLOWLOG focuses on server-side command execution time, excluding network I/O and caller wait. Thus a slow Java request with no matching SLOWLOG entry is a realistic occurrence. See [SLOWLOG GET](https://redis.io/docs/latest/commands/slowlog-get/).

Lettuce also has an event bus for connection and topology events. Listeners/subscriptions must have clear lifecycles, brief callbacks, and be unsubscribed when no longer needed; see [Lettuce Events](https://redis.github.io/lettuce/advanced-usage/events/).

| Combined Evidence | Hypothesis to Check |
| --- | --- |
| Pool wait rises while command latency is low | Pool too small or connections held too long |
| Command completion rises with large responses | Transmission/reading/decoding or I/O path impacted |
| Many timeouts alongside reconnects/refreshes | Network/topology incident or unreachable node |
| Application latency rises alongside JVM CPU/GC | Serialization, heavy callbacks, or heap pressure |
| Server latency and slowlog rise | Expensive commands, large data, or overloaded server |
| Low errors while cache misses/fallbacks rise | TTL, eviction, namespace, or data changes |

This table guides investigation, not automatic conclusions. For instance, rising completion latency has more than one possible cause; correlate timestamps, workloads, queues, and representative traces.

## 12. Ownership Determines Who Closes Resources

| Resource | Typical Owner | Closing Behavior to Distinguish |
| --- | --- | --- |
| Self-opened Lettuce connection | Component that opened the connection | Close connection after work finishes |
| Self-created Lettuce client | Component managing the client | `shutdown()` when stopping that entire role |
| Externally supplied `ClientResources` | Component supplying the resources | Close after all sharing clients have stopped |
| Jedis pooled client | Component creating client/pool | Close client after all users have stopped |
| Connection borrowed from a pool | Borrowing task | Return to pool per API; never close the pool |
| Framework-supplied registry/exporter | Framework/platform | Never close inside a shared adapter |
| Self-created executor or scheduler | Component that created it | Stop accepting tasks, then shut down with bounds |
| Subscription/listener | Registering component | Cancel/remove when out of scope |

Lettuce distinguishes internal client-owned resources from shared resources passed in externally. A client does not automatically shut down shared `ClientResources` supplied from outside; the owner must close them once no clients use them. Rules are at [Client Resources](https://redis.github.io/lettuce/advanced-usage/client-resources/).

A DAO method injected with a client should not wrap the client in try-with-resources on every call. Doing so can shut down resources other requests are still using. Conversely, a short-lived borrowed connection or pipeline context must be returned/closed per API immediately when done.

## 13. Shutting Down in Reverse Dependency Order

A typically sound sequence for a service with workers and Redis:

```text
stop accepting new work
    ↓
stop fetchers/schedulers/retries generating more work
    ↓
wait for in-flight work within drain budget
    ↓
complete result writes, ACKs, or handoff of remaining responsibility
    ↓
close worker connections, contexts, and subscriptions
    ↓
close Redis clients/pools
    ↓
close owned shared resources and executors
    ↓
flush/close owned telemetry within remaining budget
```

Exact ordering depends on the system. For instance, message-receiving subscriptions should stop intake early, while connection-observing listeners may stay attached until client shutdown to capture final events. The principle is never closing a dependency while running work still needs it to finish its responsibilities.

### 13.1. Stopping Intake and Draining Are Two Steps

A `stopping` flag signals status, yet must coordinate properly with work admission. If a request can slip past admission at the exact moment shutdown sees zero in-flight tasks, the client could close right before that request calls Redis.

Use a state machine or proper synchronization so no new task is admitted past the stop point while already-accepted tasks remain tracked until completion or budget expiry.

### 13.2. Keep Redis Open Long Enough to Resolve Running Work

Streams workers may need Redis to write state, send retries, or ACK after processing. Closing the client first and then waiting for workers to finish strips workers of the dependency needed to complete.

Never ACK just to bring pending/in-flight counts to zero. If unfinished or not safely handed off, preserve recoverability per the job's protocol. When drain budget expires, record the count of unknown-outcome tasks and rely on idempotency/recovery rather than falsely marking success.

A pipeline must be flushed/synced and its results checked per API before concluding writes succeeded. Calling `close()` on an object is not business proof that all intended commands ran on the server.

### 13.3. Bound Waiting Times

Shutdown needs a total budget, not separate per-part timeouts that sum into an overly long wait. Use remaining deadline when draining, closing clients, and flushing exporters.

If Redis has lost network connectivity, a blocking command or reconnect must not stall shutdown forever. Use dedicated connection close/cancellation mechanisms, finite timeouts, or bounded-wait reads by design. Interrupting a thread alone does not always guarantee the current socket operation stops immediately.

Never block waiting for event-loop shutdown from inside that same event loop. Shift lifecycle coordination to an appropriate thread or use framework async APIs.

## 14. Spring and Shared Resources

If the framework creates connection factories, client resources, registries, and exporters, use the framework's lifecycle hooks to order shutdown. Do not attach multiple independent shutdown hooks closing the same resource just because standalone examples each show a hook.

For self-defined beans, specify explicit destroy methods or lifecycle callbacks. A bean providing resources to multiple clients must outlive those clients. A bean using a client does not own that client merely by holding a field reference.

Initialization failure paths also require cleanup. If event loops/resources were created and `connect()` fails, exception paths must still release what was created. The `finally` nesting in the metrics example demonstrates attempting cleanup of outer layers even when an inner close fails; production apps should also log and preserve cleanup errors without masking the original failure.

Shutdown duration can be observed with a dedicated metric such as `app.redis.shutdown.duration` using bounded phases, plus a summary log of remaining work counts. Never create phases named after arbitrary UUIDs or thread names.

## 15. Verifying Both Observability and Lifecycle

A useful validation checks more than "the dashboard shows numbers." Confirm metrics reflect true events and resources terminate cleanly.

| Scenario | Outcome to Verify |
| --- | --- |
| GET with existing and missing keys | Hit/miss counters rise properly; connection errors do not |
| Redis timeout | Timers/errors record data; not counted as a miss |
| Small pool under concurrent requests | Pool wait/in-flight metrics reflect queuing |
| Intentionally slow async response | Timer stops at completion, not at future creation |
| Unsubscribed reactive publisher | Not counted as an executed command |
| Executor handoff | Traces still maintain proper parent relationship |
| Agent and native enabled together | Detect duplicate spans/meters before relying on data |
| Telemetry backend unavailable | Application maintains bounded queues and wait times |
| Normal shutdown | Stop intake, drain, then close; exporter finishes after retained spans |
| Shutdown while Redis fails | Terminates within budget; unfinished work counts recorded |
| Two clients sharing resources | Closing one client does not strip the other's event loop |
| Connect fails after creating resources | Resources from the failed init are not leaked |

Inspect thread dumps, server connection counts, pool metrics, and lifecycle logs after each test. Do not demand every Redis connection count drop to 0 if other components still use Redis; track the specific connections/resources belonging to the tested component.

Measure instrumentation overhead on realistic workloads: CPU time, allocations, time series counts, span counts, and exporter queues. Observability must be detailed enough to explain incidents while staying within a clear resource budget.

## 16. Self-Check Questions

1. Why is it possible for cache requests to be slow while driver command latency and SLOWLOG stay low?
2. Why does hashing `userId` before using it as a metric tag fail to solve cardinality?
3. Is the average of multiple instances' p99 values the service-wide p99?
4. Where must an async timer stop, and why is a `finally` block around future creation insufficient?
5. Does a trace ending when the caller times out prove Redis did not execute the write command?
6. Who closes `ClientResources` shared by multiple Lettuce clients?
7. Why must the Redis client remain active while draining Streams workers?
8. When shutdown budget expires with tasks remaining, what responsibility should be recorded instead of ACKing pending entries clean?

A Redis integration operates well when metrics reflect accurate boundaries, traces preserve context, and lifecycles reflect clear ownership. Together, these three help answer not only "did Redis respond," but also "where is the application waiting, what responsibilities remain, and how safely did it finish."