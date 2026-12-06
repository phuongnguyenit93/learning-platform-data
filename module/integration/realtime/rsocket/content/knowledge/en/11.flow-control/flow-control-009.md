# Propagating Demand Across Service Layers and Data Sources

In an RSocket application, backpressure is useful only when receiver demand propagates all the way from the connection to the place generating data. If a client only wants 20 records, yet the controller, service, or repository loads an entire million records into memory, the data flow can still overload the system even though the RSocket protocol supports `REQUEST_N`.

With `INTEGRATION_REALTIME_RSOCKET`, the entire processing chain must be designed around Reactive Streams: the client originates demand, RSocket translates demand into protocol frames, handlers forward publishers through service layers, and data sources produce data according to consumption capacity. This lesson focuses on keeping that demand chain unbroken and recognizing points that can break it.

## 1. Demand Travels from Subscriber to Publisher

In Reactive Streams, subscribers request data by item count rather than byte count. After subscribing, the subscriber calls `Subscription.request(n)` to ask the publisher to emit up to `n` additional items. When it needs to stop, the subscriber calls `cancel()`.

At the RSocket boundary, demand is represented by frames:

- `REQUEST_STREAM` or `REQUEST_CHANNEL` opens the interaction and carries Initial Request N, the initial number of payloads the requester wants to receive.
- `REQUEST_N` adds demand on an active stream.
- With Request-Channel, each direction has independent demand: the client requests payloads sent by the server, and the server requests payloads sent by the client.
- `CANCEL` cancels the stream; cancellation should propagate to the publisher to stop work and release resources.

When frames enter a reactive application, the RSocket implementation links the network-side subscriber's demand to the publisher's `Subscription.request(n)`. Inside the application, controller, service, and repository layers do not send `REQUEST_N` frames to each other; they propagate demand signals via Reactive Streams. Only at the protocol boundary does the implementation map that demand into RSocket frames.

```text
Client subscriber
      |
      | request(n)
      v
RSocket requester  ---- REQUEST_N(n) ---->  RSocket responder
                                                |
                                                | Subscription.request(n)
                                                v
                                          @MessageMapping
                                                |
                                                v
                                           Service Flux
                                                |
                                                v
                                         Repository Flux
                                                |
                                                v
                                           Data source
```

Data flows from the source up to the client; demand flows in reverse, from the subscriber back to the publisher. When the consumer lowers demand or cancels the subscription, that signal can travel back up the chain to curb further data reads.

## 2. Keeping Publishers Across Application Layers

A good implementation pattern is for each layer to return `Mono` or `Flux`, composing publishers with reactive operators. The controller does not collect all results, the service does not self-subscribe, and the repository does not convert results into a large collection before returning.

Example: a client subscribes to device telemetry history. The client receives a stream of `Reading` items:

```java
Flux<Reading> readings = requester
    .route("telemetry.history")
    .data(new HistoryQuery(deviceId, from, to))
    .retrieveFlux(Reading.class);
```

The RSocket handler returns the publisher from the service:

```java
@Controller
public class TelemetrySocketController {
    private final TelemetryHistoryService historyService;

    public TelemetrySocketController(TelemetryHistoryService historyService) {
        this.historyService = historyService;
    }

    @MessageMapping("telemetry.history")
    public Flux<Reading> history(HistoryQuery query) {
        return historyService.stream(query);
    }
}
```

The service continues returning the publisher from the repository:

```java
@Service
public class TelemetryHistoryService {
    private final TelemetryRepository repository;

    public TelemetryHistoryService(TelemetryRepository repository) {
        this.repository = repository;
    }

    public Flux<Reading> stream(HistoryQuery query) {
        return repository
            .findByDeviceIdAndCapturedAtBetweenOrderByCapturedAtAsc(
                query.deviceId(), query.from(), query.to()
            )
            .map(this::toReading);
    }

    private Reading toReading(TelemetryEntity entity) {
        return new Reading(entity.deviceId(), entity.capturedAt(), entity.value());
    }
}
```

The repository uses R2DBC's reactive API:

```java
public interface TelemetryRepository
        extends ReactiveCrudRepository<TelemetryEntity, Long> {

    Flux<TelemetryEntity>
    findByDeviceIdAndCapturedAtBetweenOrderByCapturedAtAsc(
        String deviceId,
        Instant from,
        Instant to
    );
}
```

In this chain, the handler does not call `collectList()` to build a `List<Reading>`. The service only maps each entity, and the repository emits data via its publisher. When the client has not requested more items, upstream demand can pause at the subscriber boundary; when the client cancels, cancellation can propagate to the query so the driver releases the cursor or related resources if supported by the driver.

This is how backpressure is preserved end-to-end: each layer stays reactive and avoids pre-consuming data that downstream has not yet requested.

## 3. Operations That Break or Alter Demand

Simply using `Flux` does not guarantee backpressure stays intact. Certain operations cause a publisher to consume eagerly, retain many items in memory, or alter upstream requesting behavior.

| Operation | Impact on demand | Safe usage |
|---|---|---|
| `collectList()` / `collectMap()` | Must consume the entire source before emitting a collection. | Use only when data is small and bounded and business logic truly needs the full result. |
| `block()` / `blockFirst()` | Turns reactive execution into synchronous waiting; can occupy threads and stall event loops. | Avoid in reactive controllers/services; preserve publishers or convert at a controlled blocking boundary. |
| `subscribe()` inside a service | Creates a detached subscription, stripping the caller of demand, error, and cancellation control. | Return the publisher to the caller and let the lifecycle-owning layer subscribe. |
| `buffer()` / `bufferTimeout()` | Accumulates multiple items before emitting a batch. | Bound batch size and duration; account for latency and memory. |
| `publishOn()` | Moves execution to another scheduler and usually introduces a queue/prefetch. | Pick an appropriate scheduler and prefetch; avoid unbounded queues. |
| `flatMap()` | Allows multiple inner publishers to run concurrently and usually prefetches. | Bound concurrency/prefetch; do not assume output order is preserved. |
| `onBackpressureBuffer()` | Can retain items when downstream is slow. | Set capacity limits and full-buffer overflow rules. |

### 3.1. Collecting All Data

The following code breaks streaming characteristics at the service layer:

```java
public Mono<List<Reading>> loadAll(HistoryQuery query) {
    return repository.findByDeviceId(query.deviceId())
        .collectList();
}
```

`collectList()` must wait for the source publisher to complete before emitting one `List`. If the source holds millions of items, the entire list can sit in heap before the client receives the first item.

If the client needs to scan data over time, return `Flux<Reading>` directly. If business logic requires a page of results, use pagination with a bounded page size and return pages incrementally; do not call `collectList()` on an unbounded source.

### 3.2. Limiting Concurrency and Prefetch

`flatMap` is useful when each item needs to call an asynchronous service. However, without bounded concurrency, a fast source can spawn too many pending tasks:

```java
Flux<EnrichedReading> enriched = readings
    .flatMap(reading -> enrichmentService.enrich(reading), 8, 16);
```

In this example, up to eight inner publishers are processed concurrently; prefetch 16 adjusts how many items are pre-requested from each inner publisher per the Reactor API. These numbers are illustrative configuration choices and must be measured under real load. If input order must be preserved, consider `concatMap`:

```java
Flux<EnrichedReading> ordered = readings
    .concatMap(enrichmentService::enrich);
```

`concatMap` preserves processing order at the cost of reduced parallelism. Choose the operator based on ordering requirements and downstream service capacity.

### 3.3. Shaping Upstream Request Rate

`limitRate` can break upstream requests into smaller batches to avoid requesting a large quantity all at once:

```java
Flux<Reading> controlled = repository
    .findByDeviceId(deviceId)
    .limitRate(64);
```

This shapes demand inside the pipeline. It is not a byte limit, does not replace buffer limits, and does not guarantee every underlying layer emits exactly 64 items at a time. Subsequent operators can still reshape demand.

## 4. Backpressure-Aware vs. Non-Backpressure-Aware Data Sources

Backpressure reaches the source only if the adapter or driver can translate demand into data-reading actions. Different data sources offer different levels of support.

| Source | Throttling capability | Design approach |
|---|---|---|
| R2DBC reactive database | Driver can read results on demand and supports cancellation depending on driver/database. | Return `Flux` directly; use bounded queries and verify driver cursor behavior. |
| Reactive HTTP client | Can propagate demand through response body publisher. | Do not aggregate bodies into large byte arrays if streaming is needed; cap response sizes. |
| Reactive message consumer | Depends on connector and broker; may use request/prefetch or pause/resume. | Configure prefetch, consumer count, and ack policies; verify broker semantics. |
| JDBC or blocking APIs | No native reactive demand inside blocking operations. | Run on a bounded scheduler, read by pages or finite batches. |
| Callbacks/hot event sources | May emit independently of subscriber speed. | Use finite buffers, drop/latest, or pause/resume if supported by the source. |

### 4.1. Reactive Databases

With R2DBC, returning `Flux` from a repository gives the driver an opportunity to fetch results on demand. Actual behavior still depends on the driver, database, and query execution plan. A query with a heavy sort or aggregation can still require significant database resources; application backpressure does not automatically make a query cheap.

Combine streaming with:

- Appropriate filter predicates and time ranges.
- Indexes supporting query predicates and sort orders.
- Projections selecting only required columns.
- Result limits or pagination when users do not need full history.
- Cancellation tests to ensure cursors and connections return to the pool.

### 4.2. Legacy Blocking or JDBC Sources

If a blocking API must be integrated, do not call it directly on an event-loop thread. Isolate the blocking call on the bounded elastic scheduler:

```java
Mono<LegacySnapshot> snapshot = Mono
    .fromCallable(() -> legacyClient.fetchSnapshot(deviceId))
    .subscribeOn(Schedulers.boundedElastic());
```

This snippet isolates a blocking call, but does not turn that API into streaming. If `fetchSnapshot` loads everything into memory, it still does so. For large datasets, use a paginated or cursor-based API with finite page size:

```java
record LegacyPage(List<LegacyRow> rows, String nextCursor) {}

Flux<LegacyRow> fetchAllPages(String cursor) {
    return Flux.defer(() -> Mono
        .fromCallable(() -> legacyClient.fetchPage(deviceId, cursor, 200))
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(page -> Flux.fromIterable(page.rows())
            .concatWith(page.nextCursor() == null
                ? Flux.empty()
                : fetchAllPages(page.nextCursor()))
        )
    );
}

Flux<LegacyRow> rows = fetchAllPages(null);
```

Each API call loads at most 200 records. `concatWith` subscribes to the next page only after all records of the current page have been emitted; `Flux.defer` keeps page fetching lazy. This is an illustrative example to adapt to real cursor types and API semantics. Production implementations must handle errors, expired cursors, cancellation, and verify no further pages are queried after downstream cancels. Check that blocking APIs do not hold transactions or connections open too long.

### 4.3. Hot Sources and Callbacks

A hot source such as a device SDK callback can emit events even when the subscriber has not requested any. Such sources do not automatically honor demand. The adapter must define behavior when the consumer is slow:

- **Finite buffer:** hold up to a set number of events, then signal overflow or apply a full-buffer policy.
- **Drop:** discard new or old events according to the chosen policy.
- **Latest:** keep only the latest value when intermediate values lose relevance, such as cursor coordinates.
- **Pause/resume:** instruct the source to pause emission when the subscriber falls behind, if the SDK supports it.
- **Durable queue:** write events to durable storage if data loss is unacceptable.

Do not choose `LATEST` for financial commands or events requiring complete processing. Overflow policies must reflect data semantics, not performance alone.

## 5. Propagating Demand Through Request-Channel

In Request-Channel, there are two independent demand chains. For client → server, the server subscribes to the client's command publisher. For server → client, the client subscribes to the server's update publisher.

Example server receiving commands and returning updates:

```java
@MessageMapping("device.control")
public Flux<DeviceState> control(Flux<DeviceCommand> commands) {
    return commands
        .concatMap(command -> deviceService.apply(command));
}
```

Server demand on `commands` throttles how many commands the client sends up. Client demand on `DeviceState` throttles how many states the server sends down. `concatMap` processes commands sequentially; if `deviceService.apply` slows down, demand on upstream drops down the reactive chain. Conversely, if the client reads states slowly, outbound demand can decrease independently without necessarily halting the client from sending commands up.

Do not put an unbounded queue between the two directions to hide speed mismatches. If processing speeds must be decoupled, bound the queue, define an overflow policy, and measure queue depth.

## 6. Cancellation Must Also Propagate Across Layers

Backpressure is not only about requesting more data. When a user closes a screen or cancels a subscription, cancellation should propagate back through RSocket, handler, service, and repository.

For example, when the client cancels `Flux<Reading>`:

1. The client-side subscriber calls `cancel()`.
2. The RSocket requester sends a stream cancellation signal (CANCEL) to the responder.
3. The server-side handler and publisher receive cancellation.
4. The service stops work that is no longer needed.
5. The repository/driver gets an opportunity to cancel the query or release cursors and connections.

Resource cleanup depends on whether publishers and drivers support cancellation properly. If a service performed a detached `.subscribe()` or offloaded work onto an executor without tracking a cancellation handle, work may continue running after the client leaves.

With `doFinally`, you can observe termination or cancellation signals at a given layer:

```java
public Flux<Reading> stream(String deviceId) {
    return repository.findByDeviceId(deviceId)
        .doFinally(signal -> log.debug(
            "Telemetry stream ended: device={}, signal={}",
            deviceId,
            signal
        ));
}
```

Do not treat a termination log as sole proof that all underlying resources have been freed; verify pools, cursors, and off-thread tasks in integration tests.

## 7. How to Design a Backpressure-Aware Pipeline

When designing realtime streams or historical data streams, answer these in order:

1. **Who is the final subscriber?** Identify the UI, downstream service, or broker consuming the data and how it requests items.
2. **Which layers carry demand?** Each layer should return `Mono`/`Flux` and preserve publishers rather than self-subscribing or collecting everything.
3. **Does the source support demand?** Check whether the driver, broker, callback API, or adapter supports pause, cursors, or pagination.
4. **Which operators introduce prefetch or buffering?** Explicitly document concurrency, prefetch, batch sizes, and queue limits.
5. **What happens when the consumer is slow?** Choose waiting, finite buffer, drop/latest, source throttling, or durable storage.
6. **What does cancellation release?** Check whether queries, cursors, connections, tasks, and inner publishers stop.
7. **Which metrics provide observability?** Monitor demand, emission/consumption rates, queue depth, processing times, overflow counts, and cancellation counts.

A well-backpressured pipeline does more than avoid memory errors. It keeps the system stable under shifting data rates, avoids wasted work, and allocates resources according to actual consumer capacity.

## 8. Common Mistakes

- **Controller returns `List` instead of `Flux`:** data is collected before RSocket can stream items on demand.
- **Service calls `.subscribe()` itself:** caller loses control over demand, errors, and cancellation.
- **Using `collectList()` on large or infinite sources:** all data can occupy heap and cannot emit early.
- **Adding an unbounded `onBackpressureBuffer()`:** turns a producer-consumer speed gap into uncontrolled memory growth.
- **Using excessive `flatMap` concurrency:** many tasks and pending results can occupy resources simultaneously.
- **Assuming R2DBC makes queries automatically cheap:** reactive drivers do not replace indexes, result limits, and query design.
- **Putting blocking APIs on the event loop:** stalls other streams sharing the same event loop.
- **Failing to test cancellation:** the client has left the session, yet queries or callbacks keep producing data.

## 9. End-to-End Testing and Observability

To prove demand propagates across layers, test at the integration level rather than testing a single operator in isolation:

1. Create a data source able to count emitted items.
2. Subscribe the client with a small initial demand, e.g., 5 items; verify the server does not pre-read vastly beyond configured prefetch/buffer limits.
3. Request additional items and verify the source resumes emitting accordingly, accounting for operator prefetches.
4. Cancel the subscription mid-stream; verify CANCEL reaches the server and the source stops reading or frees its cursor.
5. Slow down the consumer; verify queues do not grow unboundedly and overflow policies engage.
6. Insert `collectList`, `publishOn`, `flatMap`, or blocking adapters in test pipelines to observe how demand/buffers change.
7. For Request-Channel, test demand separately for command and update streams.

In production, observe at minimum requested item counts, emitted item counts, consumed item counts, prefetch/concurrency, queue depth, query duration, per-item processing duration, cancel counts, and overflow counts. Tag metrics with a stream or correlation ID so individual sessions can be traced.

## 10. Conclusion

Demand controls load effectively only when propagated end-to-end from the RSocket subscriber through handlers, services, and repositories down to the data source. Preserve `Mono`/`Flux` across layers, avoid `block()`, `subscribe()`, and unintended full collection; bound prefetch, concurrency, and buffers; use proper adapters for blocking or hot sources; and verify cancellation frees resources. When a source cannot obey demand, choose a bounded policy such as pause/resume, batching, drop/latest, or durable queues grounded in business semantics.
