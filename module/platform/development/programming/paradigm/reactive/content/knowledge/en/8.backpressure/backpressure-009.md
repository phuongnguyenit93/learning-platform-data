# Sources That Cannot Slow Down and the Limits of Backpressure

Backpressure allows a consumer to signal how much data it is ready to receive, helping a publisher regulate its emission rate. This mechanism works well when the data source can cooperate: it can wait for demand, pause reading, slow down, or fetch more data only when the subscriber asks. Yet many external sources lack that capability. Sensors, library callbacks, UI events, UDP datagrams, or devices emitting on their own schedule can keep producing elements even while the consumer is busy.

When a source cannot slow down, Reactive Streams demand does not stop data from appearing externally. The adapter must decide whether to hold data in memory, drop elements, keep the latest value, sample, signal an overload error, or write data to a storage system capable of ingesting it. Each choice carries different business implications. No single backpressure policy can simultaneously guarantee preserving every element, using bounded memory, and accepting a source permanently faster than the consumer indefinitely.

## 1. Backpressure only throttles sources that can cooperate

In the Reactive Streams contract, the subscriber sends demand via `Subscription.request(n)`. The publisher can use that demand to decide when to fetch or emit more elements. For example, a publisher reading a file in chunks can read the next chunk only after downstream requests it; a reactive database driver can fetch additional rows when needed; a message broker can reduce delivered messages or pause the consumer.

These sources can adjust behavior based on downstream demand. When the consumer is slow and demand drops or temporarily hits zero, the source can wait without accumulating extra data in the adapter's memory.

Conversely, a push source without a demand protocol can invoke a callback at any time:

```java
sensor.addListener(reading -> process(reading));
```

The sensor device decides when to emit `reading`. The consumer cannot call `request(1)` on this API if the API provides no corresponding method. Wrapping the callback in a `Flux` integrates it with Reactor, but does not magically add rate-control capability to the sensor.

Sources can be divided into three groups to choose a strategy:

| Source type | Throttling capability | Examples | Handling approach |
| --- | --- | --- | --- |
| Pull or demand-aware | Can wait and read only on demand | Chunked file readers, reactive drivers, credit-based APIs | Propagate demand to the source and limit requested elements |
| Pausable push | Can pause/resume or slow down to some extent | Certain message consumers, socket readers, SDKs with flow control | Bridge demand to source pause/resume, prefetch, or credits |
| Unthrottlable push | Continues emitting at an external pace | Sensors, callbacks without flow control, UDP telemetry | Choose bounded buffer, drop/latest, sampling, error, or durable storage |

Actual capability depends on the source's API and protocol. A message broker may support prefetch or acknowledgements while still having limits on producer speed; a socket may be subject to TCP flow control yet an application callback can still push data faster than processing. Identify which boundary can genuinely be throttled.

## 2. When arrival rate exceeds processing rate

Let:

- \(\lambda\): data arrival rate, in elements per second.
- \(\mu\): consumer processing rate, in elements per second.
- \(B\): maximum number of elements that can be held in the buffer.

If on average \(\lambda < \mu\), the consumer can process faster than the arrival rate over the long term. A buffer is still needed to absorb short bursts, but has the opportunity to drain back down after the burst ends.

If \(\lambda > \mu\) continuously, the queue grows roughly at the rate difference:

\[
\text{Queue growth rate} \approx \lambda - \mu
\]

If the buffer starts nearly empty and rates remain constant, the approximate time until full is:

\[
T_{\text{full}} \approx \frac{B}{\lambda - \mu}
\]

For example, a source sends 8,000 events/second, a consumer processes 5,000 events/second, and a buffer holds 60,000 elements. The mismatch is 3,000 elements/second, so the buffer can fill in about 20 seconds if load stays constant and other processing overhead is excluded.

| Time | Pending elements |
| ---: | ---: |
| 0 seconds | 0 |
| 5 seconds | 15,000 |
| 10 seconds | 30,000 |
| 15 seconds | 45,000 |
| 20 seconds | 60,000 |

This is a simplified model with constant arrival and processing rates. Real systems experience bursts, latency spikes, multiple consumers, memory limits, and serialization costs. Still, the core conclusion holds: if data arrives faster than processing capacity for an extended period and the source cannot slow down, a bounded buffer will eventually fill up. Enlarging the buffer only extends the time before overload; it does not resolve a long-term rate mismatch.

## 3. Options when a source cannot slow down

When a source does not support demand, the adapter needs an explicit policy at the data-ingestion boundary. Common options include:

| Strategy | Behavior when consumer is slow | Suitable when | Trade-offs |
| --- | --- | --- | --- |
| Unbounded buffer | Retains all pending elements | Only finite sources whose size is already controlled | Can exhaust heap if the source is large or continuous |
| Bounded buffer | Retains elements up to a limit; when exceeded, signals error or applies overflow policy | Need to retain data during bounded bursts | Requires an explicit decision when full: fail, drop, or handle otherwise |
| Drop | Discards newly arriving elements while downstream is unready | Events can be lost without corrupting state | Loses data; requires metrics and business approval |
| Latest | Retains only the newest pending value | Data represents current state | Discards intermediate states |
| Sampling/throttling | Takes only a subset of data by time or condition | Telemetry, charts, or trend monitoring | Can miss brief spikes or transient events |
| Aggregation/batching | Combines multiple elements into one processing unit | Can accumulate, count, or group by key | Must define whether aggregation preserves required meaning |
| Persist and process later | Writes data to a log/broker/storage and consumes at a sustainable pace | Events must be retained and latency is acceptable | Adds infrastructure, retention, offsets, and operational overhead |
| Signal overload | Rejects or terminates the stream when capacity is exceeded | Cannot continue with missing or delayed data | Needs system-level recovery, retries, or alerting |

No strategy fits every kind of data. For temperature readings, keeping the latest value may fit. For financial transactions, dropping a payment event is usually unacceptable. For telemetry driving trend charts, sampling may suffice; for systems detecting every threshold breach, sparse sampling can miss critical events.

## 4. Bounded buffer: absorbing bursts while defining overflow

Buffers are useful when a source has short bursts and the consumer can catch up afterward. However, a buffer must be bounded based on memory budget and maximum business-acceptable wait time.

In Reactor, `onBackpressureBuffer(maxSize)` can cap the number of elements retained while downstream has not requested enough. When the limit is exceeded, the pipeline terminates with an overflow error. For example:

```java
Flux<SensorReading> readings = sensorEvents()
    .onBackpressureBuffer(10_000);
```

This snippet sets a maximum capacity of 10,000 elements in the operator's buffer. It absorbs bursts; it does not slow down the sensor. When the buffer is full, an overflow error reports that the system can no longer retain all data under this configuration.

Buffers should be sized by element size and memory budget, not by count alone. If each element holds a large payload or references an object graph, 10,000 elements can occupy much more heap than anticipated. Also account for queues in clients, schedulers, brokers, serialization, and other layers; a single bounded buffer does not mean total system memory is bounded.

Do not use an infinite buffer to hide a slow consumer. When the source is continuous and \(\lambda > \mu\), memory grows over time until the process crashes or is killed by the OS. If every event must be preserved, move them into durable storage with managed capacity and retention.

## 5. Drop: discarding new elements when consumer has no demand

If business rules allow dropping data arriving while downstream is unready, `onBackpressureDrop` can discard those elements. A callback can be passed to count or record dropped elements:

```java
Flux<SensorReading> readings = sensorEvents()
    .onBackpressureDrop(dropped ->
        metrics.increment("sensor.reading.dropped"));
```

The operator does not slow the source down; it receives data from upstream and discards elements that cannot be forwarded under current demand. The drop callback helps observe how many elements were dropped. In applications, avoid logging every dropped element if the rate is very high; aggregated metrics usually add far less pressure.

Drop fits when data consists of independent samples and losing some samples does not distort overall results. It is unsuitable if each element represents a mandatory command, transaction, or state transition. When dropping data, state that clearly in the system contract and measure the loss rate.

## 6. Latest: keeping the most recent value instead of a history queue

For state data, the consumer sometimes needs only the newest value. `onBackpressureLatest()` retains the most recent pending element and replaces the old value if a new one arrives before downstream is ready:

```java
Flux<Temperature> currentTemperature = sensorEvents()
    .onBackpressureLatest();
```

Suppose the consumer is busy while the source emits `21.0`, `21.2`, `21.4`, `21.7` in sequence. When the consumer becomes ready again, it can receive the latest pending value `21.7`; intermediate values have been replaced. This suits dashboards showing current temperature, latest location, or latest battery status.

Latest does not fit data where every transition matters. If a device transitions from "normal" to "overheating" and back to "normal" while the consumer is busy, keeping only the latest value can cause the consumer to miss the overheating state. Choose the policy based on data semantics, not performance alone.

## 7. Sampling and data aggregation

Sampling reduces data volume by taking samples periodically or conditionally. For example, a dashboard might need only one data point every 200 milliseconds:

```java
Flux<SensorReading> chartReadings = sensorEvents()
    .sample(Duration.ofMillis(200));
```

`sample` reduces the frequency of values received downstream, but it does not stop the physical source from emitting. If callbacks still arrive very fast, the source and the adapter segment preceding the operator still have to handle those callbacks. Therefore, downstream sampling does not automatically eliminate all pressure at the source boundary; consider where sampling is placed and the capacity to handle incoming callbacks.

Another option is aggregating multiple elements into one result. For instance, instead of storing every reading, the system can compute min, max, sum, and count over a time window. This preserves summary information while losing the original detailed sequence. Aggregation must be defined according to analytical requirements and data reconstruction needs.

For event data that can be accumulated, batching can reduce overhead of downstream calls or database writes. Yet large batches increase latency and memory; small batches increase I/O count. Measure both throughput and latency to pick the right size.

## 8. Signaling an error when ingestion capacity is exceeded

If data loss is unacceptable and there is no durable store, terminating the pipeline with an error can be safer than silently dropping elements. `onBackpressureError()` turns lack of demand into an error instead of continuing to retain data:

```java
Flux<PaymentEvent> payments = paymentCallbacks()
    .onBackpressureError()
    .doOnError(error -> alertOperations("Payment stream overloaded", error));
```

This example illustrates a fail-fast policy. When the consumer cannot accept elements per demand, the pipeline emits an overflow error; the application needs monitoring and recovery mechanisms. An overflow error does not automatically make an external source stop firing callbacks. The adapter must deregister listeners or change source state if possible; otherwise callbacks may continue arriving.

For critical transactions, fail-fast is only one part of the design. You need to know which events were received, which remain unprocessed, from which offset replay can start, and whether operations are idempotent. Without a durable source to replay from, terminating the pipeline can lose arrived-but-unprocessed events.

## 9. Wrapping an unthrottlable callback into a Flux

Many Java libraries expose only listeners or push callbacks. You can use `Flux.create` to convert a callback into a `Flux` and tie cleanup to cancellation. When the source cannot slow down, pick an appropriate overflow strategy:

```java
Flux<SensorReading> readings = Flux.create(sink -> {
    Disposable registration = sensor.addListener(sink::next);
    sink.onDispose(registration);
}, FluxSink.OverflowStrategy.LATEST);
```

This example assumes `sensor.addListener` registers a listener and returns a `Disposable` to unregister it. `sink.onDispose` ensures the registration is released when the stream terminates or is cancelled. `LATEST` keeps the newest value when downstream cannot receive more; older pending values may be replaced.

Common overflow strategies of `Flux.create`:

| Strategy | Behavior |
| --- | --- |
| `BUFFER` | Retains incoming elements in a buffer; without an appropriate bound, memory can grow unboundedly |
| `DROP` | Discards newly arriving elements when downstream has no demand to receive them |
| `LATEST` | Keeps the newest pending value and replaces older values |
| `ERROR` | Signals an error when an element cannot be emitted due to lack of demand |
| `IGNORE` | Ignores demand; can cause overload or errors downstream if the consumer cannot keep up |

Do not choose `BUFFER` simply because you want "no data loss"; size capacity and handle overflow. Do not choose `IGNORE` as a way to disable backpressure, as it shifts risk onto downstream queues and consumers. `DROP`, `LATEST`, and `ERROR` all discard data or terminate the stream in certain scenarios, so they must match business semantics.

If the source API supports pause/resume or count-based requests, bridge demand to that API instead of using a drop policy. If the source supports listener removal, always bind deregistration to the sink lifecycle. If callbacks can be invoked concurrently from multiple threads, use an adapter API that handles multi-threaded emission properly and check for emission errors; do not assume every listener source serializes callbacks.

## 10. When the source supports pause, resume, or credits

Some sources do not support Reactive Streams directly yet still have their own throttling mechanisms. For example, a message consumer can pause a partition, a socket reader can stop reading further, or an API can accept a number of credits to grant. In this case, the adapter can translate downstream demand into source control commands.

General model:

```mermaid
flowchart TD
    A[Subscriber issues request(n)] --> B[Adapter receives demand]
    B --> C{Does source have flow control?}
    C -->|Yes| D[Translate demand to credit / resume]
    D --> E[Source emits within limits]
    E --> F[Adapter forwards elements]
    C -->|No| G[Apply buffer / drop / latest / error]
    G --> F
    F --> H[Consumer processes]
```

When demand runs out, the adapter can pause the source; when demand returns, the adapter resumes or grants more credits. Handle race conditions when pause/resume are called in rapid succession, cap the number of in-flight elements, and ensure cancellation closes the source or removes listeners.

With message brokers, acknowledgements typically relate to confirming processing and allowing the broker to deliver additional messages. Do not acknowledge before required work completes if processing guarantees are needed. Conversely, holding unacknowledged messages without capping their count can increase in-flight volume and cause imbalance. Prefetch, concurrency, and ack strategies must be configured together.

## 11. Durable persistence when data loss is not allowed

If the source cannot slow down and every event must be kept, in-process memory is usually not the right place to absorb a long mismatch. A durable layer such as a message broker, append-only log, or queue with retention may be needed. Producers write events to this layer; consumers read at their processing pace and commit offsets after completion.

This architecture decouples ingestion rate from processing rate, but it does not create infinite capacity. Brokers also have disk, retention, quota, partition, and write-throughput limits. If producers are continuously faster than total consumers, the backlog still grows and eventually hits a limit. At that point you must scale consumer capacity, shed input load, expand partitions if semantics allow, or apply producer-side rejection/throttling policies.

For critical data, also add:

- Event IDs or idempotency keys for safe duplicate handling.
- Offsets/checkpoints to resume from the processed position.
- Retry and dead-letter policies for unprocessable events.
- Limits on in-flight messages and batch sizes.
- Metrics for backlog age, queue depth, producer/consumer throughput, and retry rates.
- Recovery procedures when the broker fills up, consumers stop, or data exceeds retention.

Durable persistence protects data and absorbs bursts; it is not magic that makes the system process faster. If average arrival rate exceeds processing capacity over the long term, the backlog must still be addressed through capacity, throttling, or business policies.

## 12. Setting concurrency limits does not replace source backpressure

A common approach is using `flatMap` with bounded concurrency:

```java
Flux<Result> results = incomingEvents()
    .flatMap(this::processAsync, 32);
```

The parameter `32` bounds the number of concurrently subscribed inner publishers per `flatMap` semantics. This caps concurrent processing tasks, but it does not ensure an unthrottlable push source stops firing callbacks. Data can still accumulate in the adapter or queues prior to `flatMap` if the source keeps emitting.

Similarly, `limitRate` can tune how Reactor requests data from upstream in batches. It helps when upstream honors demand. If upstream is a callback source with no flow control, limiting downstream demand cannot force the device or library to stop emitting; the adapter still has to choose whether to retain or drop data.

Concurrency limits, demand limits, buffer bounds, and source throttling are distinct control layers. A system must configure them coherently so backlog is not pushed into a hidden layer.

## 13. Measuring and alerting on overload

A pipeline may not have failed yet while already approaching its limit. Observe arrival rate, processing rate, and pending data volume together. Useful metrics include:

| Metric | Meaning |
| --- | --- |
| Arrival rate | Elements emitted by the source per second |
| Processing rate | Elements completed by the consumer per second |
| Queue depth / buffer occupancy | Pending elements and percentage of capacity used |
| Oldest item age | How long the oldest element has been waiting in the queue |
| Drop count / drop rate | Number and rate of discarded elements |
| Overflow count | Number of times a buffer hit its bound or the pipeline signaled an overload error |
| In-flight count | Number of tasks dispatched but not yet completed/acked |
| Consumer latency | Time from receipt to completion of processing |

If arrival rate stays higher than processing rate, backlog age and queue depth will rise. Alerts should be based on trends and time budgets rather than waiting until the buffer is completely full. If data has a useful lifespan, even a shallow backlog that is too old can violate business requirements.

Drop metrics should be segmented by data type and reason. A dashboard may tolerate sample drops under overload; a command stream that cannot lose data requires critical alerting and a move to durable storage or source rejection.

## 14. Testing policies when the consumer is slow

Tests should deliberately create a mismatch between emission rate and request rate. Use `StepVerifier` with an initial demand of 0 to prevent the subscriber from receiving elements yet, then emit data through a test source and verify the chosen policy. With `TestPublisher`, choose an appropriate test mode to simulate a push source that can emit regardless of demand; that test intentionally checks the adapter/overflow policy when upstream ignores demand.

Conceptual example testing latest:

```java
TestPublisher<Integer> source = TestPublisher.create();

StepVerifier.create(source.flux().onBackpressureLatest(), 0)
    .then(() -> source.next(1, 2, 3))
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
```

The example illustrates downstream requesting zero elements while the backpressure operator still receives data from the source and keeps the latest value. `TestPublisher` here serves as a controllable test source emitting per scenario; the real callback source adapter must be tested separately to verify how it receives callbacks and applies the overflow strategy. Do not use a test source that intentionally violates demand to claim a Reactive Streams publisher obeys the protocol.

Cases to test:

1. Short bursts exceeding processing rate yet still fitting in the buffer.
2. Buffer reaching exact capacity and the next element triggering overflow.
3. Drop/latest retaining the exact elements expected by semantics.
4. Consumer requesting data again after a period of zero demand.
5. Cancellation removing listeners or stopping the source when the API supports it.
6. Concurrent emission from multiple threads.
7. Overflow errors being observed and triggering alerts/recovery.
8. Persistent backlog growing when the producer outpaces the consumer over time.

Do not use `Thread.sleep` to create flaky timing. Use test publishers, virtual time, or explicit synchronization to control demand and emission timing deterministically.

## 15. Process for choosing a policy for an unthrottlable source

Before connecting a source into Reactor, answer:

| Question | Design impact |
| --- | --- |
| Can the source pause, resume, or accept credits? | If yes, bridge demand to flow control; if no, choose an overflow policy |
| Is element loss permitted? | Choose drop/latest/sample only when business rules allow |
| Which element loss causes the least harm? | Choose drop incoming, latest, or sampling per semantics |
| Must all events survive restarts? | Use a durable broker/log/store instead of RAM buffers |
| What is the largest burst and how long does it last? | Size buffers from arrival rate, processing rate, and memory budget |
| Does the average rate exceed consumer capacity? | Increase capacity, shed load, scale consumers, or renegotiate source contract |
| What action is needed on overload? | Signal error, alert, pause source, route to durable store, or reject data |
| Who releases listeners and resources? | Tie cleanup to cancellation and terminal signals |

Test with representative traffic and worst-case bursts, not just average rates. Define heap limits, wait times, acceptable data loss rates, and recovery behavior on overflow. If an explicit policy cannot be stated, the pipeline lacks a safe overload contract.

## 16. Common misconceptions

- **Assuming `request(n)` always slows external sources down:** only sources or adapters supporting demand/flow control can actually throttle.
- **Wrapping a callback in `Flux` and thinking end-to-end backpressure exists:** the adapter still needs buffering, drop, latest, error, or demand wired to the source API.
- **Using an infinite buffer to prevent data loss:** if arrival rate exceeds processing rate over the long run, heap will grow to its limit.
- **Increasing buffer size to solve sustained overload:** larger buffers only delay filling up and increase latency.
- **Confusing backpressure buffers with replay:** buffers serve elements waiting for the current consumer; replay serves late-subscribing subscribers.
- **Using drop/latest for transactional events:** can drop mandatory state transitions or leave business data inconsistent.
- **Using sampling for alerts without analyzing short spikes:** can miss transient threshold breaches.
- **Assuming concurrency limits automatically limit push sources:** they bound concurrent processing tasks, not callback sources.
- **Using `IGNORE` to bypass demand:** can push overload into downstream queues or consumers and make failures harder to trace.
- **Assuming a broker has infinite capacity:** backlog still grows if producers continually exceed total consumer capacity.
- **Not measuring arrival rate, processing rate, and queue age:** the system can overload silently before clear errors appear.

## 17. Key takeaways when integrating push sources

Backpressure is an important mechanism for regulating data streams, but it can slow a source down only when the source participates in flow control. For sensors, callbacks, or push protocols that cannot pause, the adapter must decide which data is retained, dropped, aggregated, sampled, persisted, or rejected. Bounded buffers absorb bursts; drop and latest fit certain state data; sampling and aggregation reduce load when business rules permit; durable brokers/logs protect events that require complete processing.

Design the policy before the source begins emitting, bound memory at every layer, attach cleanup to cancellation, and monitor both arrival and processing rates. When arrival rate exceeds consumption capacity over an extended period, the system must increase capacity, shed load, persist a bounded backlog, or reject data under an explicit contract. No Reactor operator can invent a slowdown capability that the physical source or external API does not provide.
