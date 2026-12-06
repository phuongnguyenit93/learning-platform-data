# Queue Depth, Delivering Messages, Enqueue, Dequeue, and Processing Rate

> **Chapter:** Monitoring  
> **Scope:** Reading and interpreting queue metrics in **ActiveMQ Classic** and **Artemis**: pending message count, dispatched but unacknowledged messages, enqueue/dequeue counters, and processing rates over time. This guide focuses on **accurately measuring backlog and throughput**, without repeating producer/consumer configuration or the entire metrics ecosystem.

A dashboard showing **12,000 messages** in a queue is not enough to conclude whether the system is healthy or about to stall. That number might be backlog waiting for consumers, might be dominated by messages already dispatched but not yet ACKed depending on how the provider defines the metric, or might reflect a queue growing briefly while consumers are still catching up smoothly. To know what is really happening, you must read **multiple metrics together and as a time series**.

In this guide, the core concepts are normalized as follows:

- **Queue depth / pending:** number of messages waiting to be dispatched to a consumer.
- **Delivering / in-flight:** number of messages already handed off by the broker to consumers, for which completion (ACK/commit) has not yet been recorded by the broker.
- **Enqueue count:** cumulative counter of messages added to the queue.
- **Dequeue / acknowledged count:** cumulative counter of messages acknowledged/removed from pending state according to broker accounting.
- **Processing rate:** number of messages whose processing the application completes per unit time; this is an **application-layer** metric and must be distinguished from broker dispatch or ACK rates.

Different brokers use different attribute names and accounting boundaries. Therefore, do not assume identical semantics from similar metric names; map them into a shared observability model while retaining each provider's native metrics.

## 1. State model of a message

```mermaid
stateDiagram-v2
    [*] --> Enqueued: Producer sends
    Enqueued --> Pending: Broker accepts into queue
    Pending --> Delivering: Broker dispatches to consumer
    Delivering --> Acknowledged: Consumer ACK / transaction commit
    Delivering --> Pending: Rollback / connection lost
    Pending --> Expired: TTL expires
    Pending --> DeadLetter: Delivery limit exceeded
    Acknowledged --> [*]
    Expired --> [*]
    DeadLetter --> [*]
```

A queue generally has at least two separate state sets to observe:

1. **Pending messages:** the broker holds the message and has not yet successfully handed it to a consumer.
2. **Delivering messages:** the broker has dispatched the message and is waiting for consumer acknowledgment. The message can still be redelivered if the session rolls back, the consumer dies, or the connection drops before ACK is recorded.

Thus:

\[
\text{Outstanding} \approx \text{Pending} + \text{Delivering}
\]

This sum **applies only when the two metrics represent disjoint sets**. Some UIs or adapters report a queue size that already includes another state; read the attribute semantics for your broker version before adding them. Never mechanically add `QueueSize + InFlightCount` if your exporter's `QueueSize` already includes in-flight messages.

### 1.1. Four different questions from one dashboard

| Question | Primary metric | How to read it |
|---|---|---|
| How many messages are waiting? | Pending / queue depth | Undispatched backlog. |
| How many messages are consumers holding? | Delivering / in-flight | Work that left pending but is not yet ACKed/committed. |
| How many did the broker accept and finish? | Enqueue/dequeue or added/acknowledged counters | Cumulative counters; take deltas over time. |
| How many did the application actually process? | Handler success/failed counters and duration | Measured at the business layer; do not substitute dispatch rate. |

### 1.2. Low pending does not guarantee a healthy system

For example, with a large consumer prefetch, the broker dispatches thousands of messages to a consumer group whose handlers are stuck on the database. In that state:

- Pending queue depth can drop very quickly.
- Delivering/in-flight climbs high.
- Dequeue/ACK barely moves.
- Processing age and handler latency increase.

If you alert only on high pending depth, the dashboard can miss the case where **consumers are holding all messages and failing to process/ACK them**. Conversely, low in-flight paired with high pending can indicate missing consumers, throttled consumers, or blocked dispatch.

## 2. Metric definitions and interpretation

| Normalized metric | Data type | Meaning | What it does NOT prove |
|---|---|---|---|
| `queue_pending_messages` | Gauge | Messages waiting for dispatch. | Does not show whether the queue is growing fast or slow from a single point. |
| `queue_delivering_messages` | Gauge | Dispatched messages waiting for ACK/commit. | Does not mean consumers are actively running business code at scrape time. |
| `queue_messages_added_total` | Counter | Total messages added to the queue since counter initialization. | Not the current number of messages in the queue. |
| `queue_messages_acked_total` | Counter | Total messages recorded as acknowledged by the broker. | Does not prove external side effects outside JMS occurred exactly once. |
| `queue_messages_expired_total` | Counter | Total expired messages per broker accounting. | Should not be lumped into business processed counts. |
| `queue_messages_dead_lettered_total` | Counter (if exposed by broker/exporter) | Total messages moved/terminated under dead-letter policy. | Not successful consumer processing. |
| `queue_consumer_count` | Gauge | Number of consumers registered on the queue. | Does not prove consumers are healthy or able to process. |
| `listener_handler_completed_total` | App counter | Times the handler completed its logic. | Can increment again on redelivery after a commit failure. |
| `listener_handler_duration_seconds` | Histogram/Timer | Handler execution duration. | Does not include all time spent waiting in the queue. |

**Gauges and counters differ:** queue depth, in-flight, and consumer count can go up or down, so they are gauges. Enqueue/dequeue/expired are cumulative counters, so use `rate()`/deltas; never treat the raw counter value as a rate.

### 2.1. Enqueue count is not queue depth

Suppose the broker has received 100,000 messages in total since the queue was created:

```text
EnqueueCount = 100000
DequeueCount =  97000
Pending      =   2500
Delivering   =    500
```

`EnqueueCount=100000` is cumulative history. Pending 2,500 and delivering 500 represent current state. In this example, total outstanding is roughly 3,000 if the two sets are disjoint. The difference between enqueue and dequeue **does not always equal pending + delivering**, because expirations, dead-lettering, purges, transfers, scheduled messages, and broker-specific counter definitions can change the balance.

### 2.2. Dequeue/ACK does not mean exactly-once business completion

The broker records an ACK when the JMS consumer acknowledges the message or commits its transaction. However, a consumer can:

- Commit to the database and lose its connection before committing JMS: the message may be redelivered.
- Commit JMS after the handler returns while offloading the side effect to a background task: the broker considers delivery complete even if that task later fails.
- Hit a poison message and roll back: delivery count rises while dequeue/ACK does not increase accordingly.

Therefore, separate **broker ACK rate** from **application business success rate**. For payment/order workflows, also track business idempotency keys, duplicate counts, and database transaction outcomes.

## 3. ActiveMQ Classic: reading queue statistics via JMX

Classic exposes MBeans for the broker and individual destinations. For queue `orders.in`, the ObjectName typically looks like:

```text
org.apache.activemq:type=Broker,brokerName=localhost,
    destinationType=Queue,destinationName=orders.in
```

This is an illustrative ObjectName; `brokerName` must match the actual instance, and special characters in destination names must be escaped according to JMX ObjectName rules. The broker must have JMX enabled (`useJmx="true"` in broker config if declared explicitly) and the management port secured.

### 3.1. Commonly used Classic attributes

| QueueViewMBean attribute | Operational meaning | Type |
|---|---|---|
| `QueueSize` | Number of messages currently reported in the queue; read alongside `InFlightCount` to interpret pending/dispatched per version. | Gauge |
| `InFlightCount` | Messages dispatched but not yet confirmed complete. | Gauge |
| `EnqueueCount` | Total messages enqueued since statistics/queue initialization. | Counter |
| `DequeueCount` | Total messages dequeued/acknowledged per Classic accounting. | Counter |
| `DispatchCount` | Total dispatches to consumers. Redeliveries can increment dispatch count further. | Counter |
| `ConsumerCount` | Number of consumers subscribed to the queue. | Gauge |
| `ExpiredCount` | Total expired messages recorded. | Counter |
| `AverageEnqueueTime` | Average enqueue time per provider-exposed statistics. | Gauge/statistic |
| `MaxEnqueueTime` | Maximum enqueue time per provider-exposed statistics. | Gauge/statistic |

Statistics can reset when the broker restarts, a destination is recreated, or statistics are reset. Attach **broker identity, destination identity, and uptime** to your data so negative deltas are never treated as real rates.

### 3.2. Example reading MBeans via Java JMX

The snippet below connects to a **separately configured JMX RMI endpoint** on a Classic broker; it is not the OpenWire URL `tcp://...:61616`. Configure the JMX remote port, authentication, and TLS/firewall for your environment. Never expose unauthenticated JMX to the Internet.

```java
import java.util.HashMap;
import java.util.Map;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public final class ClassicQueueMetrics {
    private ClassicQueueMetrics() {}

    public static void main(String[] args) throws Exception {
        String serviceUrl =
            "service:jmx:rmi:///jndi/rmi://broker-a:1099/jmxrmi";

        Map<String, Object> environment = new HashMap<>();
        // Load credentials from secret manager/environment variables as needed.
        // Never write username/password directly in source code.

        JMXServiceURL url = new JMXServiceURL(serviceUrl);
        try (JMXConnector connector =
                     JMXConnectorFactory.connect(url, environment)) {
            MBeanServerConnection mbs =
                    connector.getMBeanServerConnection();

            ObjectName queue = new ObjectName(
                "org.apache.activemq:type=Broker,"
                + "brokerName=localhost,"
                + "destinationType=Queue,"
                + "destinationName=orders.in");

            print(mbs, queue, "QueueSize");
            print(mbs, queue, "InFlightCount");
            print(mbs, queue, "EnqueueCount");
            print(mbs, queue, "DequeueCount");
            print(mbs, queue, "DispatchCount");
            print(mbs, queue, "ConsumerCount");
            print(mbs, queue, "ExpiredCount");
        }
    }

    private static void print(
            MBeanServerConnection mbs,
            ObjectName objectName,
            String attribute) throws Exception {
        Object value = mbs.getAttribute(objectName, attribute);
        System.out.printf("%s=%s%n", attribute, value);
    }
}
```

This program reads a **snapshot**; it does not compute rates because it samples only once. In real environments, run a periodic collector and store timestamps/counters in a time-series database. If `InstanceNotFoundException` occurs, check the broker name, queue name, JMX registration, and `useJmx`; do not conclude the queue does not exist solely from a wrong ObjectName.

### 3.3. Broker-level metrics to place next to queue metrics

Classic BrokerView MBean also exposes metrics such as:

- `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage`: broker resource pressure.
- `CurrentConnectionsCount`, `TotalConnectionsCount`: current connections and historical total.
- `TotalEnqueueCount`, `TotalDequeueCount`: broker-wide statistics.
- `Uptime`/`UptimeMillis`: helps detect restarts and counter resets.

Rising queue pending combined with steadily rising broker store usage is typically a sign of accumulating persistent backlog. Low pending with high in-flight can point to large consumer prefetch or stuck handlers. Always look at **queue, broker, and OS/JVM** together.

## 4. Artemis: queue metrics and management API

Artemis exposes queue statistics via management/JMX. A QueueControl ObjectName typically has a structure like:

```text
org.apache.activemq.artemis:
  broker="broker-a",
  component=addresses,
  address="orders.in",
  subcomponent=queues,
  routing-type="anycast",
  queue="orders.in"
```

`broker`, `address`, `routing-type`, and `queue` must match the actual topology; verify ObjectName syntax and exposed attributes against your running Artemis version. Use the management console or JMX `MBeanInfo` to confirm rather than hardcoding a guessed ObjectName from the queue name.

### 4.1. Commonly needed QueueControl metrics

| Artemis QueueControl attribute | Interpretation | Type |
|---|---|---|
| `MessageCount` | Messages currently managed in the queue per Artemis semantics. | Gauge |
| `DeliveringCount` | Messages currently being delivered to consumers and not yet completed. | Gauge |
| `MessagesAdded` | Total messages added to the queue. | Counter |
| `MessagesAcknowledged` | Total messages acknowledged. | Counter |
| `MessagesExpired` | Total expired messages. | Counter |
| `MessagesKilled` | Total messages removed/moved via broker dead-letter/killed mechanisms. | Counter |
| `ConsumerCount` | Number of consumers on the queue. | Gauge |
| `ScheduledCount` | Number of messages currently scheduled for future delivery. | Gauge |

Attribute names may differ across releases/management layers. Check your broker's MBean attribute list or management API before writing an exporter. `MessageCount` and `DeliveringCount` are two distinct metrics in QueueControl; **do not add or subtract them with a universal formula if an exporter/console already merges them**.

### 4.2. Artemis queues and addresses are not the same metric level

Artemis separates **address** (routing) and **queue** (message storage). One address can have multiple queues, such as multicast subscriptions or multiple anycast bindings. Therefore:

- Track `queue="orders.work"` per individual binding.
- For multicast topics, each subscription queue has its own pending/delivering/ack counters.
- Address totals may not equal any single queue; when summing queues, avoid counting the same logical event multiple times in fan-out topologies.
- DLQ and expiry queues are separate queues; do not merge them into normal processing backlogs.

### 4.3. Classic and Artemis do not share one exact metric naming scheme

| General concept | Classic JMX | Artemis QueueControl |
|---|---|---|
| Pending/depth | `QueueSize` (read alongside `InFlightCount`) | `MessageCount` |
| Delivering/in-flight | `InFlightCount` | `DeliveringCount` |
| Enqueue cumulative | `EnqueueCount` | `MessagesAdded` |
| ACK/dequeue cumulative | `DequeueCount` | `MessagesAcknowledged` |
| Expired | `ExpiredCount` | `MessagesExpired` |
| Dead-letter/killed | Per DLQ/destination statistics; may require measuring the target queue | `MessagesKilled`/DLQ metrics per release |
| Consumer count | `ConsumerCount` | `ConsumerCount` |

The mapping above is an **observability concept**. If migrating exporters between the two brokers, keep both native metrics and normalized metrics; document how expired, DLQ, scheduled, in-flight, and resets are handled. Do not name a metric `dequeue_total` if it already sums expired and DLQ counts when you intend to compare it against `MessagesAcknowledged`.

## 5. Calculating enqueue rate, dequeue rate, and processing rate

Counters are cumulative values. To get a rate, take the **counter delta over a time interval**:

\[
\text{rate} = \frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

Where `C` is a counter that did not reset during the interval and `t_2-t_1` is in seconds. The typical unit is **messages/second**.

### 5.1. Manual calculation example

A queue is scraped twice, 60 seconds apart:

| Counter | First read | After 60 seconds | Delta | Rate |
|---|---:|---:|---:|---:|
| EnqueueCount | 10,000 | 13,000 | +3,000 | 50 msg/s |
| DequeueCount / MessagesAcknowledged | 9,000 | 11,400 | +2,400 | 40 msg/s |
| ExpiredCount | 100 | 130 | +30 | 0.5 msg/s |

In this window, the broker accepted roughly **50 msg/s** and ACKed roughly **40 msg/s**. Assuming counters share the same scope with no resets, queue transfers, or other removals, the backlog tends to grow by roughly **10 msg/s** (excluding expired/killed/transferred per semantics). This signals a need to examine consumer capacity.

Do not conclude queue depth must increase by exactly 600 messages: in-flight counts, expiry, DLQs, purges, scheduled messages, transaction rollbacks, and other operations also apply. Always compare against the **actual pending/delivering gauges**.

### 5.2. Application processing rate differs from dequeue rate

Suppose the broker ACKs 40 messages/s while the application records only 35 handler completions/s. Possible reasons:

- Some messages were ACKed after being discarded by policy or handled via rejection logic.
- The handler metric only tracks one business success branch while broker ACKs cover other valid branches.
- Application metrics were lost on process restarts or scraped from only one instance.
- The handler counter incremented before JMS commit, then the commit failed and the message redelivered; the same message can be counted as successful multiple times.

Name metrics accurately, for example:

- `listener_handler_completed_total`: times the processing method finished in code.
- `listener_handler_failed_total`: times the handler threw an error.
- `business_operations_committed_total`: business operations committed in the source of truth (e.g., DB/outbox).
- `queue_messages_acked_total`: messages acknowledged by the broker.

Never label `handler_completed_total` as “business exactly-once”. If the business transaction commits but the JMS commit fails, the handler may re-run; the handler metric increments twice while the business operation is recorded once via idempotency.

### 5.3. Backlog trend

Let:

- `λ_in`: enqueue rate (messages/s).
- `λ_ack`: broker acknowledged/dequeue rate (messages/s).
- `λ_exp`: expiry rate (messages/s).
- `λ_dlq`: dead-letter/killed rate (messages/s), if exposed separately.

An approximate backlog growth rate:

\[
\text{net growth} \approx \lambda_{in} - \lambda_{ack}
                              - \lambda_{exp} - \lambda_{dlq}
\]

**Use this formula only when the counters have disjoint semantics and DLQ/expiry are not already counted in the chosen ACK/dequeue metric.** If the broker already counts a removal type in dequeue count, subtracting it again double-counts. In operations, compare `deriv(queue_pending_messages[window])` with counter rates to spot discrepancies and investigate activity missing from the equation.

If `λ_in > λ_ack` persists, the backlog grows. If `λ_ack > λ_in` for long enough, the backlog should drain. When both are nearly equal, queue depth may stabilize, yet you still must inspect message age and p95/p99 handler latency.

### 5.4. Estimating drain time

When current backlog is `B`, average arrival rate is `λ_in`, and ACK rate is `λ_ack`, if `λ_ack > λ_in`, the approximate drain time is:

\[
\text{drain ETA} \approx
\frac{B}{\lambda_{ack}-\lambda_{in}}
\]

Example: 18,000 pending messages, arrival 20 msg/s, ACK 80 msg/s:

\[
\text{ETA} \approx \frac{18\,000}{80-20}=300\text{ seconds}
\]

This estimate assumes steady load, no large bursts, no concurrency changes, no added retries/expirations, and consumer throughput not degrading with queue depth. If `λ_ack ≤ λ_in`, there is no finite drain ETA under this model; scale consumer capacity or throttle producers first.

### 5.5. Counter resets and negative deltas

After a broker restart, queue recreation, management statistics reset, or exporter target change, a counter can return to 0. When `C(t_2) < C(t_1)`:

- Never compute a negative rate as real throughput.
- Mark a counter reset/restart and start a new measurement window.
- Keep broker identity and process start/uptime labels to distinguish two instances with the same hostname.
- With Prometheus, use `rate(counter[5m])` instead of naive snapshot subtraction; Prometheus handles counter resets within a range vector when enough samples exist.

If a queue is deleted and recreated with the same name, the new counters do not continue the old queue's history. Store queue identity/creation time for accurate analysis.

## 6. Reading backlog alongside message age and consumer count

Queue depth is only a **count**; it does not tell how long messages have waited. A queue with 5,000 messages arrived in the last 10 seconds can be healthier than a queue with 50 messages waiting 4 hours.

### 6.1. Queue age and enqueue time

Track at minimum:

- **Oldest message age:** age of the oldest message still pending.
- **Age distribution:** p50/p95/p99 time from enqueue until processing begins.
- **Handler duration:** time from handler start to completion.
- **End-to-end latency:** from business event creation to business operation commit.

Classic can expose statistics like `AverageEnqueueTime`/`MaxEnqueueTime`; verify exact names/units for your release and MBeans. With Artemis, use suitable management metrics or add an application timestamp to compute age. A portable approach is having the producer set a `createdAtEpochMs` property:

```java
long createdAt = System.currentTimeMillis();
message.setLongProperty("createdAtEpochMs", createdAt);
```

In the consumer:

```java
long createdAt = message.getLongProperty("createdAtEpochMs");
long queueAgeMs = Math.max(0L,
        System.currentTimeMillis() - createdAt);
queueAgeTimer.record(queueAgeMs, TimeUnit.MILLISECONDS);
```

This measures **business event age** if the timestamp is set when the event originates; it includes time before broker enqueue. To measure pure queue residence time, record `enqueuedAt` at the successful send boundary or use the broker's enqueue timestamp when exposed by the provider. Host clocks must be synchronized (NTP) with clock skew handled; never treat timestamps from untrusted clients as absolute truth.

### 6.2. Consumer count is not processing capacity

`ConsumerCount = 10` with low throughput can occur because:

- Consumers are blocked on a database or HTTP call.
- Large prefetch drives high in-flight counts and uneven message distribution.
- Some consumers are connected but not receiving due to selectors or authorization.
- Handlers serialize on a global lock or transaction.
- The queue holds large messages, causing slow paging/disk I/O or serialization.

Always pair `ConsumerCount` with `DeliveringCount`, ACK rate, handler latency, error rate, and resource metrics.

### 6.3. Distinguishing backlog patterns

| Pending | Delivering | ACK rate | Possible symptom | What to check |
|---|---|---|---|---|
| Rising | Low | Low | No consumers, consumers not receiving, wrong queue selector/routing. | Consumer count, destination bindings, ACLs, prefetch/dispatch. |
| Low | High | Near 0 | Consumers holding many messages while processing/ACK is stuck. | Handler latency, DB/HTTP, thread dumps, in-flight age. |
| Rising | High | Rising but below enqueue | Consumers active but capacity cannot keep up with producers. | Arrival vs. ACK rate, concurrency, downstream limits. |
| Falling | Low | High | Queue draining normally. | Age p95/p99 and business success to confirm. |
| Stable | High | Roughly equals enqueue | System may be in steady state while holding large in-flight batches. | Prefetch, consumer fairness, memory, and transaction duration. |
| Low | Low | Low | Queue may be empty or producers are idle. | Enqueue rate, producer count, upstream health. |

## 7. Measuring application-layer processing rate with Micrometer

Broker metrics show whether messages were enqueued/dispatched/ACKed. To know **how many times the listener method actually completed**, instrument the handler. In Spring Boot, Micrometer registers Counters/Timers into `MeterRegistry`; with the Prometheus registry and Actuator enabled, metrics are exposed via a suitably secured scrape endpoint.

Jakarta JMS listener example:

```java
package lab.monitoring;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredOrderListener {
    private final OrderService orderService;
    private final Counter handlerReturned;
    private final Counter handlerFailed;
    private final Timer handlerDuration;

    public MeasuredOrderListener(
            OrderService orderService,
            MeterRegistry registry) {
        this.orderService = orderService;
        this.handlerReturned = Counter.builder(
                        "listener.handler.returned")
                .tag("queue", "orders.in")
                .register(registry);
        this.handlerFailed = Counter.builder(
                        "listener.handler.failed")
                .tag("queue", "orders.in")
                .register(registry);
        this.handlerDuration = Timer.builder(
                        "listener.handler.duration")
                .tag("queue", "orders.in")
                .publishPercentileHistogram()
                .register(registry);
    }

    @JmsListener(
        destination = "orders.in",
        containerFactory = "ordersListenerFactory")
    public void onMessage(String payload) {
        long startedAtNanos = System.nanoTime();
        try {
            orderService.process(payload);
            // Counts normal method return; does not assert JMS commit.
            handlerReturned.increment();
        } catch (RuntimeException failure) {
            handlerFailed.increment();
            throw failure; // Rethrow so container transaction rolls back.
        } finally {
            handlerDuration.record(
                    System.nanoTime() - startedAtNanos,
                    TimeUnit.NANOSECONDS);
        }
    }
}
```

`OrderService` is the application's business service; `process` should be idempotent by business key. Add `spring-boot-starter-actuator` and an appropriate registry (such as the Prometheus registry) to expose metrics to Prometheus. This example does not configure HTTP endpoints or authentication itself; production deployments must secure the metrics endpoint.

### 7.1. Meaning and limits of the three application metrics

- `listener.handler.returned` increments when the method returns normally. It measures **completed handler invocations**, not committed ACKs.
- `listener.handler.failed` increments when the handler throws a `RuntimeException`. If the broker redelivers, one message can increment the counter multiple times.
- `listener.handler.duration` measures method execution time. It excludes time waiting in the queue and time spent by the broker committing after the method returns.

Do not name this counter `orders_paid_total` if it only counts method returns. For true business success, increment/record within the source-of-truth transaction (e.g., committed outbox record) or query a database event log. Likewise, do not increment a success metric **after the handler returns** from another thread while assuming the JMS transaction committed.

### 7.2. Measuring message age in the handler

You can add a Timer for queue residence/event age:

```java
long createdAt = message.getLongProperty("createdAtEpochMs");
long ageMs = Math.max(0L,
        System.currentTimeMillis() - createdAt);
queueAge.record(ageMs, TimeUnit.MILLISECONDS);
```

This snippet assumes a handler receiving `jakarta.jms.Message` with an injected `Timer queueAge`. If the timestamp is set by the producer before enqueue, the metric reflects **event age** rather than pure broker wait time. To measure queue residence precisely, use the broker-exposed enqueue timestamp or instrument at enqueue/dispatch boundaries.

## 8. Metric normalization and Prometheus queries

Classic JMX and Artemis QueueControl use different attribute names. A collector/exporter should map them onto a **normalized metric contract**:

| Normalized metric | Classic source | Artemis source | Suggested labels |
|---|---|---|---|
| `activemq_queue_pending_messages` | QueueSize after verifying semantics | MessageCount | cluster, broker, queue |
| `activemq_queue_delivering_messages` | InFlightCount | DeliveringCount | cluster, broker, queue |
| `activemq_queue_messages_added_total` | EnqueueCount | MessagesAdded | cluster, broker, queue |
| `activemq_queue_messages_acked_total` | DequeueCount per verified accounting | MessagesAcknowledged | cluster, broker, queue |
| `activemq_queue_messages_expired_total` | ExpiredCount | MessagesExpired | cluster, broker, queue |
| `activemq_queue_consumer_count` | ConsumerCount | ConsumerCount | cluster, broker, queue |
| `app_listener_handler_returned_total` | Micrometer app metric | Micrometer app metric | service, queue |
| `app_listener_handler_failed_total` | Micrometer app metric | Micrometer app metric | service, queue |

These are **normalized metric names defined by your observability system**, not a guarantee that default exporters emit those exact names. For Classic, handle `QueueSize`/`InFlightCount` according to your version. For Artemis, preserve address/queue/routing-type distinctions, especially for multicast subscription queues.

Never add high-cardinality labels like `JMSMessageID`, payload, `businessRequestId`, customer ID, or exception message to time-series metrics. Those belong in logs/traces; putting them in labels can cause unbounded Prometheus series growth.

### 8.1. Recording rules for rates

```yaml
groups:
  - name: activemq-queue-rates
    interval: 30s
    rules:
      - record: activemq:queue_enqueue_rate:5m
        expr: |
          sum by (cluster, broker, queue) (
            rate(activemq_queue_messages_added_total[5m])
          )
      - record: activemq:queue_ack_rate:5m
        expr: |
          sum by (cluster, broker, queue) (
            rate(activemq_queue_messages_acked_total[5m])
          )
      - record: activemq:queue_expiry_rate:5m
        expr: |
          sum by (cluster, broker, queue) (
            rate(activemq_queue_messages_expired_total[5m])
          )
```

These recording rules assume the collector normalizes labels/counters as shown in the table. `rate()` handles counter resets better than two-snapshot subtraction, but requires enough samples in the window and a stable time-series identity.

### 8.2. Common PromQL queries

**Per-queue enqueue rate:**

```promql
sum by (cluster, broker, queue) (
  rate(activemq_queue_messages_added_total[5m])
)
```

**Per-queue ACK rate:**

```promql
sum by (cluster, broker, queue) (
  rate(activemq_queue_messages_acked_total[5m])
)
```

**Current backlog:**

```promql
activemq_queue_pending_messages
```

**Pending depth growth rate (messages/second):**

```promql
deriv(activemq_queue_pending_messages[10m])
```

**Handler failure ratio over total handler completions:**

```promql
sum by (service, queue) (
  rate(app_listener_handler_failed_total[5m])
)
/
clamp_min(
  sum by (service, queue) (
    rate(app_listener_handler_failed_total[5m])
    + rate(app_listener_handler_returned_total[5m])
  ),
  0.000001
)
```

The failure ratio query is meaningful only if both counters describe **one handler invocation** and share the same labels. If uninstrumented exceptions, handler crashes, or process deaths occur before scraping, the observed ratio can underreport reality.

### 8.3. Alert rules: growing backlog, zero consumers, stalled in-flight

```yaml
groups:
  - name: activemq-queue-alerts
    rules:
      - alert: ActiveMQQueueBacklogHigh
        expr: activemq_queue_pending_messages > 10000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High queue backlog"
          description: "Pending messages exceeded threshold for 10 minutes."

      - alert: ActiveMQQueueBacklogGrowing
        expr: deriv(activemq_queue_pending_messages[10m]) > 10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Queue backlog continuously growing"
          description: "Pending growing faster than 10 messages/second over the window."

      - alert: ActiveMQQueueWithoutConsumer
        expr: |
          (activemq_queue_pending_messages > 0)
          and on (cluster, broker, queue)
          (activemq_queue_consumer_count == 0)
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Queue has backlog but no consumers"

      - alert: ActiveMQQueueDeliveriesStalled
        expr: |
          (activemq_queue_delivering_messages > 100)
          and on (cluster, broker, queue)
          (rate(activemq_queue_messages_acked_total[5m]) < 1)
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Many messages delivering but low ACK rate"
```

The thresholds `10000`, `10 msg/s`, `100 in-flight`, and `1 ACK/s` are **syntax examples only**. Size them based on each queue, bursts, SLAs, and real capacity; a large batch queue may be normal at 10,000 messages, whereas a payment queue with 100 aged messages may already be critical.

### 8.4. Do not use queue depth as the only alert

A useful alert suite should combine:

- **Stock levels:** pending, delivering, scheduled.
- **Trends:** enqueue rate, ACK rate, pending growth.
- **Age:** oldest message age, p95/p99 queue wait.
- **Capacity:** consumer count, handler throughput/duration, downstream saturation.
- **Errors:** rollbacks/redeliveries, expired, DLQ, handler failures, reconnects.

Alert on **sustained conditions** to avoid false positives from brief bursts. Use critical alerts when a queue has backlog with zero consumers or when oldest age breaches SLA, rather than alerting every time queue depth crosses a static number.

## 9. Example reading Artemis QueueControl via JMX

For Artemis, you can query the QueueControl MBean similarly to Classic, though the ObjectName and attributes follow the Artemis management model. Example:

```java
import java.util.HashMap;
import java.util.Map;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public final class ArtemisQueueMetrics {
    private ArtemisQueueMetrics() {}

    public static void main(String[] args) throws Exception {
        String serviceUrl =
            "service:jmx:rmi:///jndi/rmi://artemis-a:1099/jmxrmi";
        Map<String, Object> environment = new HashMap<>();

        ObjectName queue = new ObjectName(
            "org.apache.activemq.artemis:"
            + "broker=\"broker-a\","
            + "component=addresses,"
            + "address=\"orders.in\","
            + "subcomponent=queues,"
            + "routing-type=\"anycast\","
            + "queue=\"orders.in\"");

        try (JMXConnector connector = JMXConnectorFactory.connect(
                new JMXServiceURL(serviceUrl), environment)) {
            MBeanServerConnection mbs =
                    connector.getMBeanServerConnection();
            print(mbs, queue, "MessageCount");
            print(mbs, queue, "DeliveringCount");
            print(mbs, queue, "MessagesAdded");
            print(mbs, queue, "MessagesAcknowledged");
            print(mbs, queue, "MessagesExpired");
            print(mbs, queue, "MessagesKilled");
            print(mbs, queue, "ConsumerCount");
        }
    }

    private static void print(
            MBeanServerConnection mbs,
            ObjectName objectName,
            String attribute) throws Exception {
        System.out.printf("%s=%s%n",
                attribute, mbs.getAttribute(objectName, attribute));
    }
}
```

This is a generic JMX example; configure your Artemis JMX connector/port/authentication, use the real broker name, and verify the attribute list via the management console or `MBeanInfo`. If your environment's JMX does not expose RMI at the example URI, use the management API/console deployed there; **never open a public management port** just to run a snippet.

### 9.1. Why do we need both queue metrics and address/topology metrics?

Artemis can have multiple queues under one address. If address `orders.events` has three multicast subscription queues:

```text
Address: orders.events
  ├── Queue: billing.subscription
  ├── Queue: analytics.subscription
  └── Queue: audit.subscription
```

One event routes to all three queues, so the sum of `MessagesAdded` across the three queues can be **three times a single logical event**. This is proper topological fan-out, not erroneous broker duplication. Dashboards must retain `queue` and `routing_type` labels; address-level aggregations must clarify whether they represent **deliveries to subscriptions** or **published logical events**.

With anycast, multiple queues/bindings can also distribute messages according to routing policies. Do not sum address-level and queue-level numbers together into one combined total; they are two perspectives on the same flow.

## 10. In what order should a dashboard be read?

A dashboard for an important queue can be organized into five rows:

| Row | Panels | Operational question |
|---|---|---|
| **1. Instantaneous state** | Pending, delivering, scheduled, consumer count | Where are messages sitting right now? |
| **2. Rates** | Enqueue/s, ACK/s, handler completed/s, handler failed/s | How fast are producers and consumers running? |
| **3. Latency** | Oldest age, queue wait p95/p99, handler duration p95/p99 | How long do messages wait and how long do handlers take? |
| **4. Reliability** | Redelivery, expired, DLQ, commit/connection errors | Are messages failing or being discarded? |
| **5. Resources** | Memory/store/temp usage, free disk, JVM heap/GC, consumer downstream pools | Why is capacity degrading? |

**An illustrative snapshot:**

```text
orders.in
  pending                 12,000
  delivering                 800
  consumers                    8
  enqueue rate               90 msg/s
  broker ACK rate            55 msg/s
  handler duration p95      420 ms
  oldest pending age         11 min
  DLQ depth                   24
```

Reading the snapshot:

1. Arrival exceeds ACK by ~35 msg/s, so the backlog will keep growing if the trend holds.
2. 800 in-flight across 8 consumers averages 100 messages/consumer; check prefetch and whether consumers are slowing down.
3. Oldest age of 11 minutes shows part of the backlog has already breached SLA if the SLA is shorter; the count of 12,000 alone does not reveal that.
4. DLQ depth 24 is a separate error branch to investigate by source/error class.

These are hypothetical numbers illustrating how to read the metrics, **not recommended general thresholds**.

### 10.1. Measuring message rate and byte rate

Two queues both running at 100 messages/s—one with 1 KiB payloads and one with 1 MiB payloads—impose vastly different storage/network loads. If your broker/exporter provides size or persistent-size metrics, track:

\[
\text{byte rate} \approx \text{message rate} \times
                       \text{average message size}
\]

This is only an estimate; journals/indexes/headers/encoding and compression make storage bytes differ from payload bytes. Queue depth by **count** should be viewed alongside store usage, paging, disk I/O, and average message size.

### 10.2. Choosing a scrape interval

- Scraping too infrequently can miss short bursts, in-flight spikes, or multi-minute incidents.
- Scraping too aggressively increases JMX/management load, especially when a broker has thousands of queues.
- `rate(...[5m])` smooths bursts but reacts slower than a 1m window.
- Use shorter windows for fast detection and longer windows for trends; dashboards should allow switching ranges.

Do not query thousands of queue MBeans at very high frequencies when broker management threads are busy. Select critical queues, choose a sensible scrape interval, and avoid heavy operations (browsing/listing messages) inside periodic metric collectors.

## 11. Runbook: queue depth rising or throughput dropping

### 11.1. Diagnostic workflow

1. **Confirm the metric targets the right queue:** are broker, address, queue, routing type, and environment labels right? Are topic subscriptions being summed multiple times?
2. **Read pending and delivering together:** high pending/low in-flight differs from low pending/high in-flight.
3. **Calculate arrival and ACK rates:** take counter deltas/rates in the same window; watch for counter resets or broker restarts.
4. **Inspect consumer count and handler metrics:** are consumers present, are handler duration/error rates rising, are threads blocked?
5. **Read oldest age and p95/p99:** distinguish newly growing backlog from old stuck messages.
6. **Check expiry, redelivery, and DLQ:** low ACK rates may stem from repeated rollbacks, poison messages, or downstream outages.
7. **Correlate resource metrics:** memory/store/temp, free disk, I/O latency, heap/GC, and database pools.
8. **Restore capacity:** fix consumers/downstream systems, increase concurrency carefully, throttle producer rates, or adjust routing; never purge a queue just to zero out a dashboard.

### 11.2. Symptom matrix

| Symptom | Possible causes | Verification actions |
|---|---|---|
| Pending rising, delivering near 0 | No registered consumers, unmatched selectors, dispatch/ACL errors. | `ConsumerCount`, listener state, selectors, routing, and broker logs. |
| Pending falling, delivering rising, ACK flat | Consumers prefetching/holding messages while handlers stall or sessions fail to commit. | In-flight age, handler duration, thread dumps, downstream latency. |
| Enqueue rate > ACK rate long term | Producer rate exceeds consumer capacity. | Backlog slope, consumer throughput, downstream saturation; shed load or add capacity. |
| Enqueue rate = 0, pending still high | Producers stopped, yet consumers are not draining or old backlog remains. | Consumer count, ACK rate, oldest age, paused listeners. |
| High ACK rate yet pending not dropping | Producers are also sending fast, or metric scopes/counter mappings are inconsistent. | Compare arrival rate, pending gauge, and labels for the same broker/queue. |
| DispatchCount rising quickly, DequeueCount flat | Repeated redelivery/dispatch, consumer rollbacks, or dropped connections. | Delivery count, redelivered flag, rollback logs, DLQ. |
| DLQ rising while source pending falls | Messages moved off source per policy; not successful processing. | DLQ source metadata, error class, dead-letter counters. |
| Expired rising | TTL too short for backlog/consumer capacity or consumers offline. | Expiration policy, oldest age, TTL, and expiry destination. |
| Consumer count > 0 yet ACK rate = 0 | Consumers exist, but handlers/DB are blocked, tx hung, or messages go unACKed. | In-flight, thread dumps, DB pool, handler errors/latency. |
| Queue depth suddenly drops to 0 | Broker restart, queue recreation, purge, consumer drain, or metric reset. | Uptime, counter reset, management audit, enqueue/dequeue deltas. |
| Throughput high yet business success flat | ACK/handler return differs from business commit; duplicates/rejections/side-effect failures. | Business outbox/inbox, idempotency, error categories, and downstream logs. |
| Classic/Artemis dashboards diverge | Different mapping semantics, in-flight inclusion, address/queue scope, or expired/DLQ accounting. | Keep native metrics, compare attribute definitions, and trace a single message lifecycle. |

### 11.3. Do not “cure” a backlog by purging

Purging reduces queue depth without fixing slow consumers, bad routing, or database errors. Before purging, establish:

- Which queue, which broker, and how many messages are affected.
- Whether messages need to be preserved for audit/replay.
- Whether a DLQ/expiry queue or backup holds originals.
- Whether the business owner approved discarding them.

In production, favor controlled draining, pausing/rate-limiting producers, restoring consumers, and preserving failed messages for investigation. Purge only as an approved business decision with an audit trail.

## 12. Exercise: observing one queue across three intervals

Create a lab queue `orders.metrics`, start a producer with controllable rate, and a consumer with configurable artificial delay. Do not use production data.

### 12.1. Scenario A — producer faster than consumer

Set the producer to 100 messages/s and consumer processing to an average of 60 messages/s for 5 minutes. Every 30 seconds record:

- Pending, delivering, consumer count.
- Enqueue/dequeue cumulative counters.
- Handler completed/failed counters.
- Oldest message age.

**Expected:** enqueue rate near 100 msg/s, ACK rate near 60 msg/s; backlog trends upward at roughly 40 msg/s under steady conditions. Pending/age climb steadily; delivering depends on prefetch.

### 12.2. Scenario B — consumer stops while broker keeps receiving

Keep the producer running, and stop the listener container or shut down the consumer. Observe:

- Consumer count drops to 0.
- Enqueue counter keeps rising.
- ACK/dequeue rate drops near 0.
- Pending depth and oldest age rise.

Then restart the consumer. Watch the ACK rate and drain ETA; do not just watch consumer count go from 0 to 1 and conclude the backlog is cleared.

### 12.3. Scenario C — consumer holds messages without ACKing

Make the handler wait on a simulated downstream service or intentionally hold a transaction open. Observe:

- Pending may drop as messages are dispatched.
- Delivering/in-flight increases.
- ACK rate drops or stops.
- Handler duration and oldest in-flight age climb.

This scenario proves why **pending depth alone cannot detect every bottleneck**. End the test by stopping the handler/consumer per lab procedure; the broker may redeliver unACKed messages.

### 12.4. Scenario D — redelivery and DLQ

Send a poison payload causing the handler to roll back. Track:

- Dispatch/delivery attempts rising.
- ACKs not rising correspondingly.
- Redelivery counts increasing.
- Once broker policy exhausts attempts, DLQ depth increases and the source queue decreases.

Never record DLQ movement as successful processing throughput. Separate `dead_lettered` and `acknowledged` counters; in Classic, if no suitable direct dead-letter counter metric exists, monitor the DLQ queue and source metadata.

### 12.5. Results log table

| Timestamp | Pending | Delivering | Enqueue rate | ACK rate | Handler p95 | Oldest age |
|---|---:|---:|---:|---:|---:|---:|
| T0 — baseline | Measure | Measure | Measure | Measure | Measure | Measure |
| T1 — fast producer | Measure | Measure | Measure | Measure | Measure | Measure |
| T2 — consumer stopped | Measure | Measure | Measure | Measure | Measure | Measure |
| T3 — consumer recovered | Measure | Measure | Measure | Measure | Measure | Measure |

Do not fill the report with fabricated numbers. Use the same scrape interval and queue identity, and note any broker restarts or config changes so results remain comparable.

## 13. Self-check questions

**1.** A queue has `QueueSize=0`, `InFlightCount=500`. Can we conclude the queue finished processing all 500 messages?

**Answer:** No. Those messages are currently dispatched and not yet ACKed/committed. Inspect consumer progress, transactions, and redeliveries.

**2.** Does `EnqueueCount=1,000,000` mean the queue currently holds one million messages?

**Answer:** No. That is a cumulative counter; queue depth is a gauge of current state.

**3.** Does `DequeueCount` rising by 100/s prove the application business-committed 100 operations/s?

**Answer:** No. It reflects broker-side ACK/dequeue accounting. DB/HTTP side effects and idempotency must be instrumented separately.

**4.** Pending drops from 5,000 to 0, delivering jumps from 0 to 5,000, and ACKs do not rise. Has the queue drained?

**Answer:** Not yet. Messages may simply have been dispatched and are sitting in-flight. If consumers are stuck, they may redeliver.

**5.** Enqueue rate is 80/s, ACK rate is 100/s. Can we estimate drain ETA as pending/20?

**Answer:** You can approximate it when rates are steady and semantics match; still account for expiry/DLQ/transfers, in-flight messages, bursts, and processing capacity.

**6.** Artemis has three multicast subscription queues and each reports 100 `MessagesAdded`. Did the producer publish 300 logical events?

**Answer:** Not necessarily. One logical event can route as three deliveries to three subscription queues. Distinguish address-level publish counts from per-queue delivery counts.

**7.** Consumer count doubled, yet ACK rate stayed flat. Should we keep adding concurrency?

**Answer:** Not before finding the bottleneck. Downstream DBs, prefetch, locks, CPU, transaction duration, or message size may cap throughput.

**8.** A broker restart resets counters to 0. Prometheus shows negative rates in a custom calculation. How do you fix it?

**Answer:** Use counter-aware `rate()`/`increase()` and preserve process/broker identity; never subtract across reset boundaries.

## 14. Key takeaways

To monitor queues properly, read **pending depth, delivering/in-flight, enqueue/dequeue counters, and processing rate** together. Depth is current state; enqueue/dequeue is cumulative history; rates are deltas over time; and handler metrics reflect completed application invocations. Queue age and consumer count clarify whether a backlog is aging or simply riding a burst.

With **ActiveMQ Classic**, start from QueueViewMBean (`QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount`, `DispatchCount`, `ConsumerCount`). With **Artemis**, read QueueControl (`MessageCount`, `DeliveringCount`, `MessagesAdded`, `MessagesAcknowledged`, `MessagesExpired`, `ConsumerCount`) and keep address/queue scopes clear. Normalize metric names for comparison, but **do not erase semantic differences between brokers**.

When pending rises, compare enqueue rate against ACK rate, check in-flight counts, age, consumers, and resource metrics. When a dashboard shows queue depth at 0, still confirm no messages remain delivering, no abnormal DLQ/expiry activity occurred, and business operations actually committed. That turns broker numbers into an actionable operational picture.
