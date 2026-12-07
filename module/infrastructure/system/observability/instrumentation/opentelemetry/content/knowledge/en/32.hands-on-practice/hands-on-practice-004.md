# Instrumenting Transactions, Queues, and Processing Latency

An asynchronous business flow needs to be measured across all three stages: transaction acceptance, messages waiting in the queue, and consumer execution. If you only measure HTTP request duration, the API may appear fast even while the queue is backed up and users wait a long time for results. If you only measure queue depth, you know there is a backlog, but not how long the consumer takes per message or which operation is failing.

In a Java/Spring Boot application using OpenTelemetry, combine metrics to track overall trends and load, traces to analyze a specific transaction across producer and consumer, and logs to record contextual events or errors. This hands-on lab builds instrumentation for a checkout flow: the API accepts a transaction, enqueues a processing command, and a worker consumes the message, calls dependencies, and completes the transaction.

## 1. Objectives and Flow to Instrument

Suppose the checkout service receives an order creation request. The API validates the request, records the transaction, and publishes a message to a queue. A worker reads the message, calls inventory and payment, persists the result, and marks it completed.

~~~text
Client
  |
  | POST /orders
  v
Spring Boot API (producer)
  |  transaction count
  |  transaction duration
  |  in-flight transactions
  |  producer span
  v
Message broker / queue
  |  queue depth
  |  oldest message age
  |  enqueue-to-dequeue wait
  v
Spring Boot worker (consumer)
  |  consumer span
  |  processing duration
  |  success / failure / retry
  +----> inventory
  +----> payment
  +----> database
  |
  v
Transaction completed / failed
~~~

The instrumentation must answer these questions:

- How many transactions are accepted and completed in a given time window?
- How are success, failure, and retry rates changing?
- Is the API slow to accept transactions?
- How many messages are in the queue, and how long has the oldest message been waiting?
- How long does a message typically wait before the consumer starts processing it?
- How long does the consumer take to process a message?
- Which dependency consumes the most time?
- Is trace context propagated from producer to consumer?
- When backlog grows, is the cause a faster producer, a slower consumer, or a failing downstream dependency?

### 1.1. Distinguishing Timing Types

Do not use a single duration metric for all stages.

| Timing | Start Point | End Point | Meaning |
|---|---|---|---|
| API duration | Request enters API | API returns response | Time to accept transaction |
| Queue wait | Message enqueued | Consumer starts processing | Time message spent waiting |
| Processing duration | Consumer starts processing | Consumer finishes or fails | Execution time |
| End-to-end duration | Transaction accepted | Final result recorded | Overall transaction experience |

With asynchronous processing, API duration may reflect only the enqueue time. Do not interpret it as the time to complete the order.

## 2. Designing the Telemetry Contract Before Writing Code

Select the operations and quantities to observe. The metric names below are illustrative custom names; if OpenTelemetry semantic conventions or library instrumentation already provide corresponding metrics, prefer the standard metrics and avoid creating duplicates with the same meaning.

### 2.1. Transaction Metrics

| Metric | Instrument | Unit | Suggested Attributes |
|---|---|---|---|
| app.transaction.completed | Counter | {transaction} | transaction.type, outcome |
| app.transaction.duration | Histogram | s | transaction.type, outcome |
| app.transaction.in_flight | UpDownCounter | {transaction} | transaction.type |
| app.transaction.rejected | Counter | {transaction} | transaction.type, reason |

Counters count how many times an event occurs. Histograms capture time distributions. UpDownCounters represent active transactions by incrementing on start and decrementing on completion.

Clearly define whether `completed` means the transaction finished at the consumer or the API accepted the request. If both are needed, give them distinct metric names to avoid mixing accepted with business completed.

### 2.2. Queue Metrics

| Metric | Instrument | Unit | Meaning |
|---|---|---|---|
| app.queue.depth | Observable Gauge | {message} | Messages waiting at observation time |
| app.queue.messages.enqueued | Counter | {message} | Messages sent to the queue |
| app.queue.messages.dequeued | Counter | {message} | Messages received by consumers |
| app.queue.wait.duration | Histogram | s | Enqueue-to-dequeue time |
| app.queue.oldest_message_age | Observable Gauge | s | Age of the oldest message |
| app.queue.messages.retried | Counter | {message} | Retry count |
| app.queue.messages.failed | Counter | {message} | Messages failed or sent to dead-letter queue |

Queue depth and oldest message age usually come from broker metrics or queue administration APIs. With an external broker, do not estimate depth merely by subtracting the dequeue counter from the enqueue counter: redeliveries, purges, dead-lettering, and consumer acknowledgements can cause drift.

### 2.3. Consumer Processing Metrics

| Metric | Instrument | Unit | Suggested Attributes |
|---|---|---|---|
| app.queue.processing.duration | Histogram | s | queue.name, outcome |
| app.queue.consumer.in_flight | UpDownCounter | {message} | queue.name, consumer.group |
| app.queue.consumer.errors | Counter | {error} | queue.name, error.type |
| app.queue.consumer.batch_size | Histogram | {message} | queue.name |

If a consumer processes batches, measure both batch size and processing duration. Do not divide batch duration by message count and assume every message has the same latency; a single failing message or slow dependency can stall the entire batch.

### 2.4. Choosing Low-Cardinality Attributes

Use values from a finite set:

- `transaction.type`: `create_order`, `cancel_order`, `refund`.
- `outcome`: `success`, `error`, `rejected`.
- `queue.name`: `orders`, `payments`, `inventory`.
- `consumer.group`: `checkout-worker`.
- `error.type`: `timeout`, `validation`, `dependency_unavailable`.

Do not put unique values into metric attributes:

- `transaction.id`, `order.id`, or `message.id`.
- Trace ID or Span ID.
- User ID, email, or session ID.
- Custom exception messages.
- URL paths containing raw IDs.

Unique identifiers are better suited for trace or log attributes according to data policies. Metrics need aggregatable dimensions with controlled cardinality.

## 3. Instrumenting Transactions in Java/Spring Boot

Start by defining the start and end points of a transaction. Use `System.nanoTime()` to measure elapsed time within the same JVM; do not use `System.currentTimeMillis()` for durations because the system clock can be adjusted.

### 3.1. Creating Metric Instruments

Example component using the OpenTelemetry API:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.LongUpDownCounter;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.stereotype.Component;

@Component
public class TransactionTelemetry {
    private static final AttributeKey<String> TYPE =
        AttributeKey.stringKey("transaction.type");
    private static final AttributeKey<String> OUTCOME =
        AttributeKey.stringKey("outcome");

    private final LongCounter completed;
    private final DoubleHistogram duration;
    private final LongUpDownCounter inFlight;

    public TransactionTelemetry(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.checkout");

        completed = meter.counterBuilder("app.transaction.completed")
            .setDescription("Number of completed business transactions")
            .setUnit("{transaction}")
            .build();

        duration = meter.histogramBuilder("app.transaction.duration")
            .setDescription("Time spent processing a business transaction")
            .setUnit("s")
            .build();

        inFlight = meter.upDownCounterBuilder("app.transaction.in_flight")
            .setDescription("Number of transactions currently being processed")
            .setUnit("{transaction}")
            .build();
    }

    public long begin(String transactionType) {
        inFlight.add(1, Attributes.of(TYPE, transactionType));
        return System.nanoTime();
    }

    public void finish(
        long startedAtNanos,
        String transactionType,
        String outcome
    ) {
        double elapsedSeconds =
            (System.nanoTime() - startedAtNanos) / 1_000_000_000.0;

        Attributes resultAttributes = Attributes.builder()
            .put(TYPE, transactionType)
            .put(OUTCOME, outcome)
            .build();

        try {
            completed.add(1, resultAttributes);
            duration.record(elapsedSeconds, resultAttributes);
        } finally {
            inFlight.add(-1, Attributes.of(TYPE, transactionType));
        }
    }
}
~~~

This component uses custom metrics and bounded-value attributes. `finish` must be called exactly once for every `begin`; place it in a `finally` block at the caller to ensure the `inFlight` counter decrements even when the operation throws an exception.

If the application already has instrumentation producing HTTP server duration or framework transaction metrics, do not create duplicate metrics just to have custom names. Add business metrics for concepts not yet represented by standard instrumentation.

### 3.2. Using the Component Around Transaction Boundaries

Service example:

~~~java
public OrderResult createOrder(CreateOrderCommand command) {
    long startedAt = telemetry.begin("create_order");
    String outcome = "success";

    try {
        OrderResult result = orderWorkflow.create(command);
        return result;
    } catch (PaymentTimeoutException error) {
        outcome = "error";
        throw error;
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        telemetry.finish(startedAt, "create_order", outcome);
    }
}
~~~

This is an illustrative example. In real code, distinguish `rejected`, `cancelled`, and `error` if they represent distinct business outcomes. Do not tag every HTTP 4xx as a technical error if a rejected request is a valid outcome under the contract.

### 3.3. Measuring Duration with Histograms

Histograms retain distributions so p50/p95/p99 can be calculated in the backend. Choose bucket boundaries according to SLOs and expected processing times. For instance, an operation with a 2-second SLO should have sufficiently granular boundaries around hundreds of milliseconds up to a few seconds.

Do not compute p95 by averaging precomputed averages. Use histogram aggregation and the corresponding backend percentile query.

## 4. Measuring Queue Depth, Queue Wait, and Message Age

A queue has at least three distinct perspectives:

- **Depth:** how many messages are waiting?
- **Wait:** how long did a message wait before being received?
- **Oldest age:** how long has the oldest waiting message existed?

High depth is not necessarily an incident if the consumer can clear the backlog within an acceptable time. Oldest message age and queue wait usually clarify the impact on transactions better.

### 4.1. Measuring Queue Depth

For an in-process queue, size can be read from the queue structure inside an Observable Gauge. For external brokers, prefer metrics provided by a broker exporter or management API.

Callback example:

~~~java
meter.gaugeBuilder("app.queue.depth")
    .ofLongs()
    .setDescription("Messages currently waiting in the queue")
    .setUnit("{message}")
    .buildWithCallback(measurement -> {
        long depth = queueDepthProvider.currentDepth("orders");
        measurement.record(
            depth,
            Attributes.of(AttributeKey.stringKey("queue.name"), "orders")
        );
    });
~~~

This is an API example for an Observable Gauge. The callback must be lightweight and must not perform slow network calls or database queries when the SDK collects metrics. For queue brokers, a separate scrape/exporter is usually a better data source.

### 4.2. Measuring Queue Wait Duration

Record the enqueue time in message metadata or use a broker-provided timestamp. When the consumer receives the message, compute the duration from enqueue to dequeue and record it in a histogram.

For queues within the same JVM, `System.nanoTime()` can be used since both timestamps share the same clock domain. For messages crossing brokers or multiple hosts, do not pass `nanoTime` values across processes. Use a consistently meaningful timestamp or broker timestamp; synchronize clocks and account for clock skew.

Example:

~~~java
public void onMessage(OrderMessage message) {
    long processingStartedAt = System.nanoTime();

    double queueWaitSeconds =
        Duration.between(message.enqueuedAt(), Instant.now()).toNanos()
            / 1_000_000_000.0;

    queueWait.record(
        Math.max(0, queueWaitSeconds),
        Attributes.of(QUEUE_NAME, "orders")
    );

    // Continue processing the message...
}
~~~

This code assumes `enqueuedAt` uses the same clock convention as the consumer's clock. In distributed systems, use broker timestamps or standardized timestamps and monitor clock skew. Negative or anomalous values should be flagged as timing data issues rather than silently interpreted as valid latency.

### 4.3. Measuring Oldest Message Age

Oldest message age indicates how long the oldest unprocessed message has been waiting. This metric is usually provided by the broker. If calculated manually, you need the timestamp of the oldest existing message; taking the latest message timestamp or average queue wait cannot replace it.

When depth is 0, oldest age should be represented according to the metric source's convention, typically 0 or no datapoint. Dashboards must distinguish "no messages" from "metric collection failed."

## 5. Measuring Consumer Processing Time and Retries

Queue wait ends when the consumer starts processing. Processing duration measures from that moment until the message is acknowledged, completed, or transitioned to a failed state per the contract.

### 5.1. Measuring Processing Duration

~~~java
public void process(OrderMessage message) {
    long startedAt = System.nanoTime();
    String outcome = "success";

    try {
        inventory.reserve(message);
        payment.authorize(message);
        orderRepository.markCompleted(message.orderId());
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        double seconds =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;

        processingDuration.record(
            seconds,
            Attributes.of(
                QUEUE_NAME, "orders",
                OUTCOME, outcome
            )
        );
    }
}
~~~

In a real consumer, clearly define the end point: business method return, database commit, or broker acknowledgement. If the message is acknowledged after commit, processing duration should cover whatever is needed to guarantee completion according to system semantics.

### 5.2. Measuring Retries and Dead-Lettering

A message may be processed multiple times. Measure separately:

- Consumer attempt count.
- Retry count.
- Messages moved to the dead-letter queue.
- Processing duration of each attempt.
- Total time from first enqueue to final outcome.

Do not use message ID as a metric attribute to distinguish attempts. Attempt numbers can be recorded in spans/logs if helpful and bounded; retry counters only need stable dimensions such as queue, consumer group, and error type.

### 5.3. Distinguishing Processing Errors from Delivery Errors

If the consumer receives a message but fails to process it due to a dependency timeout, that is a processing failure. If the broker cannot deliver the message, that is a delivery/broker error. These two failures have different causes and owners; dashboards should separate them.

## 6. Designing Traces for Transactions and Queues

Metrics show overall trends. Traces explain how a specific transaction traversed the API, queue, and consumer.

### 6.1. Choosing Span Boundaries

A trace might consist of:

~~~text
HTTP SERVER: POST /orders
  |
  +-- INTERNAL: checkout.accept-order
        |
        +-- PRODUCER: orders publish
              |
              | message carries trace context
              v
          queue wait (measured by metric / timestamps)
              |
              v
          CONSUMER: orders process
              |
              +-- CLIENT: inventory.reserve
              |
              +-- CLIENT: payment.authorize
              |
              +-- CLIENT: database update
~~~

Use Span Kind according to role:

- SERVER for incoming HTTP requests.
- PRODUCER for sent messages.
- CONSUMER for received and processed messages.
- CLIENT for calls to HTTP/database dependencies.
- INTERNAL for internal business operations.

Span names should describe stable operations. Do not embed transaction ID or message ID in span names.

### 6.2. Propagating Context in Messages

If the messaging library is already supported by the Java Agent or an instrumentation library, prefer auto-instrumentation and built-in propagation. For custom queues, inject/extract W3C Trace Context via message headers.

Inject example:

~~~java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

propagator.inject(
    Context.current(),
    messageHeaders,
    (carrier, key, value) -> carrier.put(key, value)
);
~~~

The consumer extracts context before creating a span:

~~~java
Context parent = propagator.extract(
    Context.root(),
    messageHeaders,
    headerGetter
);

Span span = tracer.spanBuilder("orders process")
    .setParent(parent)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();
~~~

`messageHeaders` and `headerGetter` are broker-specific adapters. Do not hand-roll the `traceparent` format; use OpenTelemetry's propagator to comply with W3C Trace Context.

### 6.3. Batches and Multiple Parent Contexts

A consumer may process a batch containing messages from multiple distinct traces. In that case, you cannot represent every message with a single parent. Use span links to link the consumer/batch span to the source contexts according to the appropriate messaging instrumentation convention.

Do not invent a fake parent span and attach all messages to it merely to get a simple trace tree.

### 6.4. Queue Wait Can Lie Outside Span Duration

If the producer span ends upon publishing and the consumer span begins only upon receiving the message, the time spent inside the broker does not necessarily appear inside a continuous span duration. This is why queue wait histograms and oldest message age are needed alongside traces.

You can create a span covering the full business transaction if lifecycle and context are designed for it, but do not keep a span active for a long duration just to replace the queue wait metric. For long wait times, metrics are usually better suited for tracking overall behavior.

## 7. Correlating Logs with Trace Context

While the consumer processes a message, logs should include the Trace ID and Span ID of the consumer span when supported by logging integration. This lets you open a trace from an elevated queue processing metric and then locate logs for the failing operation.

Useful log events:

- Message accepted or rejected.
- Consumer attempt started and finished.
- Dependency timeout or retry.
- Message moved to dead-letter.
- Business transaction completed or failed.

Do not log entire message payloads or headers. Use message type, queue name, error type, and a policy-approved correlation identifier. Do not put secrets or personal data into baggage or log attributes.

## 8. Configuring Export and Collector

Applications can export telemetry via OTLP to the Collector. Example environment variables for the Java Agent:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_PROPAGATORS=tracecontext,baggage
~~~

This example is for an internal environment. Production requires TLS/auth and appropriate endpoints. Baggage should only be enabled when the application has an explicit allowlist policy; do not transmit sensitive data.

Minimal Collector pipeline:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Illustrative configuration; verify components, TLS/auth, and endpoints for your Collector distribution and backend. Ensure Resource attributes such as `service.name` and deployment environment remain consistent across all three pipelines.

## 9. Building Dashboards for Transactions and Queues

Dashboards should display throughput, latency, outcome, and backlog.

### 9.1. Suggested Dashboard Panels

| Panel | Metric | How to Read |
|---|---|---|
| Transactions accepted/completed | Counter rate | Inbound and outbound transaction rates |
| Transaction success/error ratio | Counter by outcome | Processing quality |
| API latency p95 | Histogram | Request acceptance time |
| Queue depth | Gauge | Current backlog |
| Oldest message age | Gauge | Oldest waiting message |
| Queue wait p95 | Histogram | Wait time before consumer |
| Processing duration p95 | Histogram | Consumer execution time |
| Consumer in-flight | UpDownCounter | Active concurrency level |
| Retry/dead-letter rate | Counter rate | Signs of unstable processing |

Compare enqueue rate and completion rate. If enqueue consistently exceeds completion, backlog tends to grow. If depth is high while oldest age is low and completion rate is high, the consumer may be handling a normal traffic burst.

### 9.2. Percentile Queries

Illustrative PromQL query for p95 queue wait after metrics are converted to Prometheus naming:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, queue_name) (
    rate(app_queue_wait_duration_seconds_bucket[5m])
  )
)
~~~

Actual metric names and labels depend on the OTLP-to-Prometheus conversion rules. Verify metric exposition before using the query.

### 9.3. Alerts Should Combine Multiple Signals

A useful backlog alert may require rising queue depth alongside oldest message age or queue wait p95 crossing a threshold. Depth alone can trigger false alarms during brief traffic bursts.

Conditions to consider:

- Oldest message age exceeds threshold continuously over a window.
- Queue wait p95 exceeds target.
- Completion rate stays below enqueue rate persistently.
- Consumer error/retry rate rises.
- Queue depth approaches broker limits.

Thresholds must be based on SLOs and actual capacity, not copied uniformly across every queue.

## 10. Lab: Instrumenting an Asynchronous Checkout Transaction

### 10.1. Setup

Set up an environment containing:

- A Spring Boot API receiving order creation requests.
- A message broker with an `orders` queue.
- A consumer worker processing orders.
- Mock or test services for inventory and payment.
- OpenTelemetry Java Agent or SDK.
- OpenTelemetry Collector.
- Backends or test sinks for traces, metrics, and logs.

Set minimum Resource attributes:

- `service.name`.
- `service.version`.
- `deployment.environment.name`.

If producer and consumer are two separate services, each has its own `service.name` while propagating Trace Context across messages.

### 10.2. Phase 1: Instrument Synchronous Transactions at the API

1. Create a Counter for completed transactions.
2. Create a Histogram for transaction duration.
3. Create an UpDownCounter for in-flight transactions.
4. Instrument the transaction boundary using `begin` and `finish`.
5. Send successful requests, rejected requests, and requests that throw errors.
6. Verify that counters by outcome and duration histograms are recorded accurately.
7. Verify that in-flight returns to 0 after requests finish.

### 10.3. Phase 2: Instrument the Queue

1. Count enqueued and dequeued messages.
2. Retrieve queue depth from broker metrics or a queue provider.
3. Record enqueue timestamp in metadata using the chosen time convention.
4. When the consumer receives a message, record queue wait duration.
5. Record oldest message age if provided by the broker.
6. Create a controlled backlog by throttling consumer speed.
7. Confirm depth and oldest age rise while backlog accumulates, then drop as the consumer catches up.

### 10.4. Phase 3: Instrument Consumer Processing

1. Create a Histogram for processing duration.
2. Increment in-flight when the consumer starts and decrement when the attempt finishes.
3. Record success/error outcomes.
4. Simulate inventory timeout and payment timeout.
5. Implement bounded retries and check the retry counter.
6. Route a mock invalid message to the dead-letter queue.
7. Verify errors are classified with a stable `error.type` without using exception messages as metric dimensions.

### 10.5. Phase 4: Connect Producer and Consumer with Traces

1. Create a producer span when publishing a message.
2. Inject W3C Trace Context into message headers.
3. Extract context when the consumer receives the message.
4. Create a consumer span with parent context or links per batch semantics.
5. Create client spans for inventory, payment, and database calls if auto-instrumentation is absent.
6. Emit logs inside the consumer span.
7. Verify Trace ID spans producer/consumer and log correlation is accurate.
8. Check that no duplicate spans exist for the same dependency call.

### 10.6. Phase 5: Test Load and Failure Scenarios

Run these scenarios:

| Scenario | Observations to Verify |
|---|---|
| Low traffic, healthy consumer | Low queue depth, stable wait and processing |
| Producer speeds up | Enqueue rate rises; backlog may increase |
| Slow consumer | Queue wait and oldest age rise |
| Dependency timeout | Processing duration and errors/retries increase |
| Consumer restart | Redelivery or queue backlog per broker behavior |
| Poison message | Retries hit limit and message enters dead-letter |
| Batch processing | Batch size and links/context accurately reflect sources |
| Collector unavailable | Business processing follows policy; export failure observed |

Do not simulate production load against real brokers or backends unless a dedicated environment is provisioned.

## 11. Reading Results and Finding Bottlenecks

| Symptom | Data to Cross-Check | Investigation Direction |
|---|---|---|
| Fast API but slow transaction completion | API duration, queue wait, processing duration | Backlog or slow consumer |
| Queue depth rising continuously | Enqueue/dequeue rate, consumer in-flight | Producer exceeds capacity or consumer stalled |
| Oldest age rising while depth is small | Queue wait, retries, partitioning/ordering | Some messages stuck or consumer unable to process |
| Processing p95 rising | Consumer traces and dependency spans | Slow downstream database/API |
| Retries rising | Error type, dependency status, logs | Transient errors or unsuitable retry policy |
| In-flight persistently high | Processing duration, thread pools, broker concurrency | Worker saturation or hung operation |
| Abnormal metric series growth | Attribute sets | Unique IDs or exception messages in dimensions |
| Producer/consumer trace broken | Message headers and propagation | Faulty inject/extract or broker instrumentation disabled |
| Logs not linked to trace | Current context and logging integration | Context lost across threads/consumer |

When investigating a single transaction, use traces to inspect specific operations. When identifying system-wide trends, use metrics to examine distributions and rates. Use logs to understand errors and business state at the moment a span occurred.

## 12. Common Design Mistakes

- Measuring only HTTP request duration and concluding the whole transaction is complete.
- Using queue depth as a substitute for queue wait or oldest message age.
- Computing queue wait across two hosts using `System.nanoTime()`.
- Counting enqueue/dequeue and treating the difference as depth despite broker redeliveries, purges, or dead-lettering.
- Putting message ID, order ID, or Trace ID into metric attributes.
- Using exception messages as an error dimension.
- Incrementing in-flight without decrementing in `finally`.
- Ending the consumer span immediately after submitting an async task.
- Creating a single parent span for a batch originating from multiple source traces.
- Manually injecting/extracting headers by string concatenation instead of using propagators.
- Creating manual spans that duplicate auto-instrumentation.
- Treating API accepted as business transaction completed.
- Failing to measure retries and dead-lettering, making backlogs hard to explain.
- Using dashboards with only average durations, ignoring p95/p99.

## 13. Acceptance Checklist

- [ ] Transaction accepted and completed are defined separately.
- [ ] Counters have stable outcomes.
- [ ] Transaction duration uses a monotonic clock and records in seconds.
- [ ] In-flight increments and decrements balance on both success and failure.
- [ ] Queue depth comes from an authoritative source.
- [ ] Queue wait measures from enqueue to dequeue.
- [ ] Oldest message age is tracked if supported by the broker.
- [ ] Processing duration covers the work required up to completion/ack.
- [ ] Retries, failures, and dead-lettering have dedicated metrics.
- [ ] Metric attributes have bounded cardinality.
- [ ] Producer/consumer spans use the proper Span Kind.
- [ ] Trace Context is injected/extracted via message headers.
- [ ] Batch consumers use links when multiple parent contexts exist.
- [ ] Logs inside active spans contain Trace ID/Span ID.
- [ ] Resource identity is consistent across service and environment.
- [ ] Dashboards show throughput, latency, backlog, and outcome.
- [ ] Alerts combine backlog with queue age/wait or completion rate.
- [ ] Tests exist for timeouts, retries, redelivery, consumer restarts, and poison messages.

## Conclusion

Effective instrumentation for asynchronous transactions separates transaction duration, queue wait, queue depth, oldest message age, and consumer processing duration. Metrics reveal load, backlog, and time distributions; traces connect producer, consumer, and dependency calls; logs provide events with Trace ID/Span ID for investigation. By choosing exact boundaries, using appropriate clocks, keeping metric cardinality low, and propagating context properly through message headers, operators can tell apart a slow API, a congested queue, and a slow consumer or dependency within the same checkout flow.
