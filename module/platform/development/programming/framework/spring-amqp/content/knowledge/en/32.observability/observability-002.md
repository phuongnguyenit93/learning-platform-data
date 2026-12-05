# Queue Depth, Ready, Unacked, and Publish/Deliver/Ack Rates in RabbitMQ

## 1. Why Observe Each Stage of the Message Flow?

In the **SPRING_AMQP** module, applications typically use `RabbitTemplate` to publish messages to an exchange; routing keys and bindings determine the receiving queue; `@RabbitListener` consumes messages, updates data, and confirms completion. The system may combine retries, dead-letter exchanges (DLX), transactions, and connection recovery. When latency rises, a "sent" or "received" log is **not enough** to tell where the system is bottlenecked.

```mermaid
flowchart LR
    P["Producer / RabbitTemplate"] -->|"publish"| EX["Exchange orders.events"]
    EX -->|"routing / enqueue"| Q["Queue orders.work"]
    Q -->|"deliver"| C["@RabbitListener"]
    C -->|"DB commit"| DB[("Orders DB")]
    C -->|"ack / nack / reject"| Q
    Q -->|"dead-letter if configured"| DLQ["orders.dead"]
```

Questions to answer:

- How many messages are **waiting to be delivered** and how many are **delivered but not yet acked**?
- How much faster is publishing than processing? Is backlog growth sustained?
- Are consumers truly inactive, stuck after receiving, or simply processing long batches?
- Is a very high deliver rate a good sign, or a requeue/redelivery loop?
- How do broker metrics combine with Spring AMQP latency, exceptions, and transactions?

This lesson explains **queue depth, ready, unacked** along with **publish, deliver, ack, and redeliver rates** accurately; practiced with RabbitMQ CLI, the Management HTTP API, Prometheus/Grafana, and Spring Micrometer Observation. The focus is on **classic/quorum queues over AMQP 0-9-1**. RabbitMQ Streams have separate log retention and offset/consumer lag semantics, so these queue interpretations should not be applied directly to streams.

## 2. Distinguishing Queue Depth, Ready, and Unacked

| RabbitMQ field | Name | Meaning |
| --- | --- | --- |
| `messages_ready` | Ready | Messages in the queue **eligible for delivery** to consumers but not yet delivered. |
| `messages_unacknowledged` | Unacked | Messages **delivered** while the broker still awaits consumer acknowledgment. |
| `messages` | Queue depth / Total | Total messages remaining in the queue across both states above. |

\[
\boxed{\text{Queue depth}=\text{Ready}+\text{Unacked}}
\]

For example, a queue has:

```text
Queue: orders.work
Ready:       760
Unacked:      40
Total:       800
Consumers:     2
```

**How to read it:** 760 messages are waiting to be delivered and 40 messages have been delivered without an ack yet. You cannot infer that "40 messages are currently executing SQL" because they might be sitting in the client prefetch buffer, in transit over the network, blocked in a thread pool, or running inside the handler.

### 2.1. Message Lifecycle in a Queue

```mermaid
flowchart TD
    P["Message routed into queue"] --> R["READY"]
    R -->|"deliver / get with ack"| U["UNACKED"]
    U -->|"basic.ack"| A["Confirmed,<br/>no longer in queue"]
    U -->|"basic.nack / reject<br/>requeue=true"| R
    U -->|"basic.nack / reject<br/>requeue=false"| X["DLX if routed,<br/>or discard"]
    U -->|"connection/channel lost<br/>before ack"| R
    R -->|"TTL / max-length / policy"| T["Expired, dropped, or DLX"]
```

With **no-ack delivery**, the broker considers the message settled immediately on delivery, so it does not enter unacked as in manual acknowledgments. When using Spring AMQP `AcknowledgeMode.AUTO`, the container **sends ack automatically after the listener succeeds**; it is **not equivalent** to RabbitMQ no-ack. Spring `AcknowledgeMode.NONE` is what corresponds to broker auto-ack.

### 2.2. How to Avoid Misreading the Gauges

- **Ready = 0** does not mean everything has been processed: there may still be many unacked messages.
- **High unacked** does not by itself prove workers are hung: a large prefetch or slow processing can be normal for a short period.
- **Depth = 0** does not prove producers sent to the right queue: messages might be unroutable, expired by TTL/dropped, or sitting in a different DLQ.
- **Depth counts messages, not bytes**: inspect message bytes, RAM, disk, and broker resources separately.
- **Ack does not guarantee full business commit** if the application acks too early or executes asynchronous work after the listener returns.

## 3. Publish, Deliver, Ack, and Redeliver: Four Distinct Rates

A rate is messages/s (or protocol events/s) over a sampling interval. These metrics share the same unit yet **do not measure the same stage**.

| Metric | What is it counting? | What to watch out for |
| --- | --- | --- |
| **Publish rate** | Publishes into an exchange; at the queue level this may represent ingress into the queue. | Publishing to an exchange does not mean it routed to the desired queue. |
| **Deliver rate** | Broker deliveries to consumers or `basic.get` depending on the metric. | Redeliveries cause a single message to be delivered multiple times. |
| **Ack rate** | Messages settled by consumer acknowledgments at the broker. | Completely different from publisher confirms. |
| **Redeliver rate** | Repeated deliveries of messages that were previously delivered. | Can result from reconnects, requeues, or retries. |
| **Nack/reject rate** | Consumer rejections or negative acknowledgments. | May requeue, dead-letter, or discard depending on configuration. |

### 3.1. Exchange Publish and Queue Ingress Are Not Necessarily Equal

```text
RabbitTemplate --1 publish--> orders.events
                                  |
                    +-------------+-------------+
                    |                           |
               orders.work                 orders.audit
                 1 copy                      1 copy
```

A single publish to an exchange can:

1. **Route to no queues** because no routing key/binding matches.
2. Route to **one queue**.
3. Route to **multiple queues** when multiple bindings match.

Therefore, an exchange's publish rate **does not always equal** the sum of messages entering all queues. To know whether `orders.work` actually receives traffic, inspect queue ingress and queue depth; to detect unroutable publishes, use `mandatory`, publisher returns, and verify routing topology.

### 3.2. High Deliver Does Not Mean Fast Processing

With `prefetch=20`, a consumer can be delivered 20 messages upfront and hold them unacked while processing one by one. `Deliver` spikes at the start of a burst, whereas `ack` rises only as fast as the handler completes.

When a consumer rejects and requeues, the same message can be delivered multiple times. Hence **deliver > ack** alone is not enough to conclude queue backlog is growing; check ready, unacked, redeliveries, and the sampling window too.

### 3.3. Consumer Ack Differs from Publisher Confirm

- **Publisher confirm** tells the producer that the broker handled the publish under confirm semantics; it does not prove a consumer finished processing.
- **Consumer ack** settles delivery at the broker; it does not prove external side effects succeeded if the application orders operations improperly.

Spring AMQP `RabbitTemplate.convertAndSend(...)` can return before the application learns whether the broker confirmed. Conversely, a listener is acked by the container after the handler finishes under `AcknowledgeMode.AUTO`. Both metrics must be tracked independently.

### 3.4. Common Management API Fields

```text
message_stats.publish_details.rate       # publishes / second
message_stats.deliver_get_details.rate   # deliver + get / second
message_stats.ack_details.rate           # acks / second
message_stats.redeliver_details.rate     # redeliveries / second
```

Statistic scope depends on the endpoint (cluster overview, exchange, queue). `deliver_get` combines deliveries and `basic.get` operations; if a workload polls, separate `deliver`, `get`, and `get_no_ack` when interpreting. `...details.rate` is a rate over a recent statistics window, not a cumulative counter; some fields may be omitted when no data exists yet.

## 4. How Does a Backlog Grow and Shrink?

Assume **a single queue** where every enqueued message is eventually settled by ack, **with no TTL, purge, dead-lettering, drop, no-ack delivery, or other removal mechanism**:

\[
\Delta\text{Depth}\approx \text{Enqueued}-\text{Acked}
\]

Using average rates:

\[
\frac{\Delta\text{Depth}}{\Delta t}
\approx \lambda_{\text{queue ingress}}-\mu_{\text{ack}}
\]

Here `λ` is **messages entering the queue per second**, not necessarily the exchange publish rate; `μ` is messages acked per second. This formula estimates trends and is **not an exact law** in pipelines with retry/requeue, DLX, TTL, drops, queue deletion, or no-ack consumers.

### 4.1. Example of Backlog Growth

```text
Start time:
  ready=1.000, unacked=40, depth=1.040

Over 5 minutes:
  queue ingress = 100 messages/second
  ack rate      =  60 messages/second

Approximate depth increase:
  (100 - 60) * 300 = 12.000 messages

Expected end-of-period depth:
  1.040 + 12.000 = 13.040 messages
```

Consumers are still active and acking many messages every second, yet **the system cannot keep up** with ingress.

### 4.2. Drain Time (Estimate)

If producers stop completely and consumers sustain `60 ack/s`, a backlog of `12.000` messages would need roughly:

\[
12{,}000 / 60 = 200\ \text{seconds}
\]

If `40 ingress/s` continue arriving, net drain speed drops to `60 - 40 = 20` messages/s, taking around `600` seconds. That is only an idealized calculation: real throughput can vary with DB load, network, retries, batching, and broker resources.

**Do not use publish - deliver to estimate remaining work.** Deliver may merely move messages from `ready` to `unacked`; until acked, depth does not decrease.

## 5. Diagnostic Matrix for Ready, Unacked, and Rates

| Signal combination | Likely cause | Check next |
| --- | --- | --- |
| Ready rising, unacked ≈ 0, consumers = 0 | No consumers, listener not started, or wrong queue/vhost. | Spring listener startup, connection/auth, queue name, and consumer count. |
| Ready rising, unacked near prefetch limit, ack low | Consumers full of in-flight messages and unable to keep up. | Handler latency, DB locks, connection pool, timeouts, concurrency. |
| Ready ≈ 0, unacked high, ack ≈ 0 for a long time | Consumers received messages then hung, or forgot manual ack. | Thread dump, DB/HTTP timeouts, channels, manual ack code. |
| Queue ingress > ack sustained | Processing capacity lower than incoming rate. | Optimize business logic or scale after locating bottleneck. |
| Deliver high, redeliver high, ack low | Requeue/retry loop, consumer crashes, or poison messages. | Exception logs, retry budget, DLX/DLQ, recovery. |
| Exchange publish high, queue has no traffic | Unrouted, routed to another queue, or dropped by policy. | Routing keys, bindings, publisher returns, queue ingress. |
| Ack rising but DB data wrong | Acked before commit, fire-and-forget, or missing idempotency. | Transaction boundaries, listener code, event IDs. |
| DLQ growing even though main queue has low ready | Messages rejected/expired/dropped. | `x-death`, retry strategy, and DLX policy. |

### 5.1. Prefetch and Consumer Count

Suppose a `SimpleRabbitListenerContainerFactory` has **2 consumers**, each with `prefetch=20`. Under simple conditions, unacked can stay near **40 messages** if there is backlog and consumers keep pulling credit. This is **not always an error**.

```text
Ready = 900
Unacked = 40
Consumers = 2
Prefetch = 20 / consumer
```

If ack rate is steady and processing latency is low, high unacked can be a normal effect of prefetch. If ack rate is 0 for several minutes, that is a signal to investigate. Raising prefetch does not automatically improve throughput; messages can sit in client buffers, skewing load distribution and increasing redelivery volume on connection loss.

### 5.2. Ack and Transactions

Ideal flow with a `@Transactional` service called synchronously by a listener:

```text
Broker deliver
 -> Spring @RabbitListener
 -> service persists DB data
 -> DB commit
 -> listener returns successfully
 -> container sends ack
```

If the process crashes after DB commit but before ack, RabbitMQ may redeliver the message. Therefore **ack rate only reflects acknowledgment state at the broker**; consumers still need unique event IDs, idempotency, and proper transactions. With `AcknowledgeMode.MANUAL`, forgetting `basicAck` leaves messages unacked; with `AcknowledgeMode.NONE`, comparing ack rate to deliver rate as if manual acks were used is invalid.

## 6. A Spring Boot Pipeline to Reproduce the Charts

Example using Spring Boot with `spring-boot-starter-amqp`, Actuator, and Micrometer:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Versions come from the compatible Spring Boot BOM.

### 6.1. Connection and Listener Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /orders
    username: app
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 2
        prefetch: 20
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus,metrics
```

`default-requeue-rejected=false` here is only for the demo so errors do not create a hot requeue loop; if DLX is routed properly, rejected non-requeued messages go to the DLQ. In production, classify transient failures for bounded retry with backoff, and never expose Actuator endpoints to the unprotected Internet.

### 6.2. Exchange, Queue, Binding, DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    @Bean
    Declarables ordersDeclarables() {
        DirectExchange events = new DirectExchange("orders.events");
        DirectExchange dlx = new DirectExchange("orders.dlx");
        Queue work = QueueBuilder.durable("orders.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue dead = QueueBuilder.durable("orders.dead").build();
        return new Declarables(
                events, dlx, work, dead,
                BindingBuilder.bind(work).to(events).with("orders.created"),
                BindingBuilder.bind(dead).to(dlx).with("orders.failed"));
    }
}
```

If topology is provisioned separately via IaC/`RabbitAdmin`, runtime uses existing resources; do not redeclare queues with different arguments or you may hit `PRECONDITION_FAILED`.

### 6.3. Producer

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;

    public OrdersPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String eventId) {
        template.convertAndSend("orders.events", "orders.created", eventId);
    }
}
```

When sending steadily, exchange publish rate increases; if the routing key matches, `orders.work` receives ingress. Producers should monitor publisher confirms and returns to distinguish broker-accepted publishes from unroutable ones.

### 6.4. Slow Listener (Simulation Only)

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SlowOrdersListener {

    @RabbitListener(queues = "orders.work")
    public void onMessage(String eventId) throws InterruptedException {
        // FOR TESTING ONLY, do not sleep in a production handler.
        Thread.sleep(300);
        System.out.println("Processed event=" + eventId);
    }
}
```

With two consumers, each taking around 300 ms per message, ideal throughput is roughly `2 / 0.3 ≈ 6,7 messages/s` assuming zero overhead. If the producer sends 30/s under normal conditions, `ready` will climb. This example omits idempotency/transactions; production handlers must complete safely before returning for ack.

## 7. RabbitMQ CLI and Management API

### 7.1. Taking a Snapshot with `rabbitmqctl`

```bash
rabbitmqctl list_queues -p /orders \
  name messages messages_ready messages_unacknowledged consumers
```

Example:

```text
name         messages  messages_ready  messages_unacknowledged  consumers
orders.work  800       760             40                       2
orders.dead  12        12              0                        0
```

The CLI is useful to spot immediately which queue is growing. However, `list_queues` only returns a point-in-time snapshot; it has no rate history, so do not poll the CLI in a tight loop instead of using a monitoring system.

### 7.2. Management UI

```bash
rabbitmq-plugins enable rabbitmq_management
```

Open the Management UI (default port **15672**) and select vhost `/orders`, queue `orders.work`. Inspect **Ready / Unacked / Total / Consumers**, along with message rates including publish, deliver/get, ack, and redeliver when data is available.

The "Get messages" action in the Management UI is a message-consumption operation and can alter queue state depending on ack/requeue mode; perform it only when authorized. Manage Management UI access separately from least-privilege application users.

### 7.3. Fetching Queue Metrics via HTTP API

```text
GET /api/queues/{vhost}/{queue-name}
```

For vhost `/orders`, the leading `/` must be encoded as `%2F` in the URL. Example:

```bash
# curl may prompt for the observer password if credentials are not configured.
curl -sS -u observer \
  'http://localhost:15672/api/queues/%2Forders/orders.work' |
  jq '{
    messages,
    messages_ready,
    messages_unacknowledged,
    consumers,
    publish_per_sec: (.message_stats.publish_details.rate // 0),
    deliver_get_per_sec: (.message_stats.deliver_get_details.rate // 0),
    ack_per_sec: (.message_stats.ack_details.rate // 0),
    redeliver_per_sec: (.message_stats.redeliver_details.rate // 0)
  }'
```

**Hypothetical** output:

```json
{
  "messages": 800,
  "messages_ready": 760,
  "messages_unacknowledged": 40,
  "consumers": 2,
  "publish_per_sec": 25.4,
  "deliver_get_per_sec": 6.8,
  "ack_per_sec": 6.6,
  "redeliver_per_sec": 0
}
```

`message_stats` may be absent/null if no data exists yet or statistics collection is inactive. `// 0` in jq only tidies output; **it does not prove the real rate is 0 when the metric is missing**. In operational reporting, distinguish "no data" from "zero".

`GET /api/overview` returns cluster-wide summary statistics; do not attribute cluster-wide publish rates to a single queue. Clearly label whether a dashboard measures **queue/exchange/vhost/node/cluster**.

## 8. Prometheus/Grafana: Long-Term Observability and Alerting

RabbitMQ recommends the `rabbitmq_prometheus` plugin together with Prometheus/Grafana for production. The Management plugin is suitable for exploration/debugging but carries overhead and retains only short-term data.

### 8.1. Enabling the Plugin and Choosing Endpoints

```bash
rabbitmq-plugins enable rabbitmq_prometheus

# Aggregated metrics, no per-queue breakdown by default.
curl -sS 'http://localhost:15692/metrics'

# Detailed metrics: fetch only the required families.
curl -sS 'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics&family=exchange_metrics'
```

The Prometheus plugin port is typically **15692**. `/metrics` aggregates across objects by default to reduce overhead; `/metrics/per-object` exposes many per-object metrics but can be large and CPU-intensive. `/metrics/detailed` lets you specify `family` and filter by `vhost`/`queue`, making it well suited when you only care about specific queues.

### 8.2. Key Metric Names on `/metrics/detailed`

| Metric | Type | Meaning |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Current ready count. |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Current unacked count. |
| `rabbitmq_detailed_queue_messages` | Gauge | Ready + unacked. |
| `rabbitmq_detailed_queue_consumers` | Gauge | Current consumer count. |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Deliveries requiring ack to consumers. |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Number of messages acked. |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Number of messages redelivered. |
| `rabbitmq_detailed_exchange_messages_published_total` | Counter | Publishes to the exchange. |

`queue_coarse_metrics` provides ready/unacked/depth; `queue_delivery_metrics` provides deliver/ack/redeliver; `queue_consumer_count` provides consumer count; `exchange_metrics` provides per-exchange publishes.

Minimal `prometheus.yml` example:

```yaml
scrape_configs:
  - job_name: rabbitmq-detailed
    metrics_path: /metrics/detailed
    scrape_interval: 15s
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
        - exchange_metrics
    static_configs:
      - targets: ['rabbitmq.internal:15692']
```

In a RabbitMQ cluster, scrape the appropriate nodes and **verify label/node/cluster dimensions before summing or aggregating**. Detailed per-queue metrics may depend on the node hosting the queue; cluster-wide metrics must not be summed across every node.

### 8.3. PromQL for Queue `orders.work`

Assuming real metrics have labels `vhost="/orders"`, `queue="orders.work"` (always verify labels in Prometheus):

**Ready:**

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders",queue="orders.work"
}
```

**Unacked:**

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders",queue="orders.work"
}
```

**5-minute average ack rate:**

```promql
rate(rabbitmq_detailed_queue_messages_acked_total{
  vhost="/orders",queue="orders.work"
}[5m])
```

**Deliver rate requiring ack:**

```promql
rate(rabbitmq_detailed_queue_messages_delivered_ack_total{
  vhost="/orders",queue="orders.work"
}[5m])
```

**Redelivery rate:**

```promql
rate(rabbitmq_detailed_queue_messages_redelivered_total{
  vhost="/orders",queue="orders.work"
}[5m])
```

**Publish rate on exchange `orders.events`:**

```promql
rate(rabbitmq_detailed_exchange_messages_published_total{
  vhost="/orders",exchange="orders.events"
}[5m])
```

**Ready trend (messages/s, regression approximation):**

```promql
deriv(rabbitmq_detailed_queue_messages_ready{
  vhost="/orders",queue="orders.work"
}[10m])
```

**Only use `rate`/`increase` on counters** such as `..._total`; ready and unacked are **gauges**, so use differences over time or `deriv` when checking trends. If queues share the same name across multiple vhosts, be sure to filter `vhost`. Before creating alerts, verify metric series are complete, scrapes are clean, and avoid double-counting nodes.

## 9. What Questions Does Spring AMQP Micrometer Observation Answer?

**Broker metrics** answer how many messages remain in the queue; **Spring application metrics** help locate processing time, errors, and downstream bottlenecks. Since Spring AMQP 3.0, `RabbitTemplate` and listener containers support **Micrometer Observation**.

### 9.1. Enabling Observation

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitObservationConfig {
    @Bean("observedRabbitTemplate")
    RabbitTemplate observedRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean("observedListenerFactory")
    SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setObservationEnabled(true);
        factory.setPrefetchCount(20);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
```

To use them: inject `observedRabbitTemplate` with `@Qualifier` into your producer, or set `@RabbitListener(containerFactory = "observedListenerFactory")`. This **replaces** the default listener factory when observation is desired; do not run two factories consuming the same queue solely for monitoring.

These observations typically use names `spring.rabbit.template` and `spring.rabbit.listener`. When `observationEnabled` is on, legacy Micrometer timers on those components are replaced by observation-backed timers; do not sum both as if they were independent sources. For tracing, configure Micrometer Tracing/propagation appropriately and verify library versions.

### 9.2. Business Processing Duration

If you need to separate DB/handler time from queue wait time, wrap the service with a Micrometer `Timer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderProcessor {
    private final MeterRegistry registry;
    private final OrderBusinessService business;

    public OrderProcessor(
            MeterRegistry registry, OrderBusinessService business) {
        this.registry = registry;
        this.business = business;
    }

    public void process(String eventId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            business.applyIdempotently(eventId);
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("orders.processing")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

`OrderBusinessService` is a hypothetical business service already implemented with appropriate transactions/idempotency. Restrict tags to low-cardinality values such as `outcome` and `operation`. **Never use `eventId`/`orderId`/payload as metric labels**, as cardinality can explode; those IDs belong in controlled logs/traces with sensitive data masked.

## 10. Meaningful Dashboards and Alerts

A minimal dashboard should display on the **same time axis**:

1. **Ready, unacked, depth** per queue.
2. **Queue ingress, deliver/get, ack, redeliver** as messages/s.
3. **Consumers, prefetch, concurrency** to show actual capacity.
4. **Listener latency** (mean/p95/p99 if histograms are enabled), error rate, DB connection pool, and HTTP dependency latency.
5. **DLQ depth and retry count** to tell whether problems are simply moving to another queue.
6. **Publisher confirms/returns, connection recovery, memory/disk alarms** to catch producer/broker bottlenecks.

Example alerts; **thresholds must be tuned to your SLOs**:

| Alert | Suggested condition | What to check |
| --- | --- | --- |
| Consumers missing | `ready > 0` and `consumers == 0` for 2–5 minutes. | Is the queue intentionally scheduled, or must consumers always run? |
| Sustained backlog growth | `ready > 1.000` and `deriv(ready[10m]) > 0` sustained. | Latency SLO, traffic peaks, and normal processing throughput. |
| Unacked making no progress | `unacked > 0`, `ack rate ≈ 0` for several minutes. | Long batch or hung worker, timeouts, and DB locks. |
| Abnormal redeliveries | Redeliver rate / Deliver rate elevated above baseline. | Restarts, network glitches, poison messages, requeue loops. |
| DLQ growing | DLQ depth climbing steadily. | Schema errors, business errors, retry budget, and DLX route. |
| Publishes not entering queue | Publish/confirm rising while target queue receives nothing; returns rising. | Exchange, binding, routing key, vhost. |

`1.000 messages` may be tiny for a queue processing 10.000/s yet minutes of delay for a queue processing 1/s. Design alerts around **wait-time and processing-time SLOs**, not raw absolute counts alone.

Simple wait-time estimate when consumers run steadily:

\[
\text{Backlog delay (s)}\approx\frac{\text{Ready}}{\text{Ack rate}}
\]

Compute this only when ack rate is positive, fairly steady, and processing assumptions hold. If rate = 0, the dashboard should display "cannot estimate". This is not exact per-message latency or a hard SLA, especially with prefetch, retries, DLX, and shifting ingress rates.

## 11. Practical Diagnostic Runbook

### Case A: Ready Rising

1. Check **consumer count**. If 0, verify Spring listener started, connection/vhost/queue name are correct, and the user has read permissions.
2. If consumers > 0, check whether `unacked` is near the prefetch ceiling.
3. Compare queue ingress against ack rate over the **same time window**.
4. Inspect listener latency, DB locks/connection pool, HTTP timeouts, retry/error rates, and CPU.
5. Scale consumers only after confirming the worker is the bottleneck, to avoid pushing congestion onto the DB.

### Case B: High Unacked, Low Ack

1. With `AcknowledgeMode.MANUAL`, look for missing `basicAck` or mismatched channel/delivery tag.
2. Inspect thread dumps, latency traces, locks, timeouts, and GC pauses.
3. Check whether consumers are buffering messages due to a large prefetch.
4. Set proper timeouts and retry/DLQ; **never purge/delete the queue** just to "clear the alert".

### Case C: Very High Deliver, Rising Redelivery

1. Check for `reject/requeue=true` loops, especially poison messages.
2. Inspect retry interceptors, delayed retry queues, `x-death`, and DLX bindings.
3. Separate transient errors from permanent ones; bound retries and backoff.
4. Ensure consumers are idempotent when the DB commits but the broker never receives the ack.

### Case D: High Publish, Target Queue Receives Nothing

1. Check exchange/routing key/bindings, publish permissions, and vhost.
2. Inspect publisher confirms and returns when `mandatory=true`.
3. Distinguish **exchange** publish from per-**queue** ingress.
4. Check TTL/max-length/DLX and whether another queue or broker is receiving them.
5. Trace by correlation ID/event ID in logs/traces rather than relying only on aggregate rates.

## 12. Hands-On Verification Exercises for Each Metric

Run on a **test broker**; never purge/delete production data:

### Test 1: No Consumers

Pause the listener and publish 100 messages through the exchange into `orders.work`. With no TTL/drop and an initially empty queue: **ready≈100, unacked=0, consumers=0**.

### Test 2: Slow Consumers

Start two consumers with `prefetch=20` and a simulated 300 ms handler. Publish faster than `6–7 messages/s`. Expect `unacked` to approach 40 and `ready` to climb; ack rate reflects handler capacity. Lower handler latency and observe the backlog trend reverse.

### Test 3: Redelivery After Lost Ack

Have the service commit to the DB, then inject a fault that drops the connection/channel before the broker receives the ack. Messages may redeliver; verify `redeliver rate` rises and idempotency prevents applying business effects twice.

### Test 4: Poison Message to DLQ

Send a malformed payload; the listener throws `AmqpRejectAndDontRequeueException`. With proper DLX/binding, `orders.work` depth decreases and `orders.dead` increases. Do not treat dead-lettering as a successful ack; correlate handler errors and `x-death`.

### Test 5: Wrong Routing Key

Publish to `orders.events` with an unbound routing key. Exchange publish rate may rise while `orders.work` receives nothing. Verify publisher returns when `mandatory=true`.

After each test, record **before/after** numbers with:

```bash
rabbitmqctl list_queues -p /orders \
  name messages messages_ready messages_unacknowledged consumers

curl -sS 'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

## 13. Self-Check Questions

1. A queue has `ready=900` and `unacked=100`. What is its depth? Can you confirm those 100 messages have completed business processing?
2. What do `ready=0`, `unacked=40`, and `ack rate=0` for 10 minutes indicate?
3. Can a single publish to an exchange increase the message count of two queues? Why?
4. Why can deliver rate be high while business throughput is nearly 0?
5. Is Spring AMQP's `AcknowledgeMode.AUTO` equivalent to broker no-ack?
6. With 2 consumers and prefetch=20, does `unacked≈40` prove workers are hung?
7. Why shouldn't you use `rate(rabbitmq_detailed_queue_messages_ready[5m])` as if it were a counter?
8. Which questions does Spring AMQP Micrometer Observation answer that broker queue depth cannot?
9. Why can redeliveries still happen even after the DB transaction committed?
10. Publish rate is rising, yet the queue receives no messages: what should you check before adding more consumers?

**Answer hints:** (1) 1.000, no; (2) in-flight messages unacked and possibly stuck; (3) yes, one exchange can route to multiple queues; (4) requeue/redelivery loops or prefetch without acks; (5) no, the container acks after processing; (6) no, check latency/ack rate; (7) ready is a gauge—use `deriv`/delta; (8) handler latency, exceptions, and traces; (9) ack may not reach the broker before connection loss; (10) bindings, routing keys, returns, vhost, and queue ingress.

## 14. Summary

- **Depth = Ready + Unacked**. Ready means waiting for delivery; unacked means delivered but not yet acknowledged at the broker.
- **Publish/queue ingress rate** shows incoming flow; **deliver/get** shows deliveries; **ack rate** reflects completion progress; **redeliver rate** reflects repeated deliveries.
- **Rising ready** points to insufficient processing capacity or missing consumers. **High unacked** needs prefetch, latency, and ack rate together. **High deliver with low ack** may be a requeue loop or stalled consumers.
- **RabbitMQ broker metrics + Spring AMQP Micrometer/Observation + DB/HTTP metrics + logs/traces** are all needed to observe an asynchronous pipeline end to end.

The goal is not merely an empty queue, but **messages processed accurately, recoverably, and within latency SLOs**, even when retries, DLX, transactions, and connection recovery occur.

## References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): definitions of `messages`, `messages_ready`, `messages_unacknowledged`, Management API, and rates.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics`, `/metrics/detailed`, per-queue gauges/counters, and dashboards.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues` and metric names.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): acks, redeliveries, and publisher confirms.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): `observationEnabled` on templates/listeners.
- [Spring AMQP — Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): `spring.rabbit.listener`, `spring.rabbit.template`, and conventions/tags.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ack mode, prefetch, concurrency, and requeue policy.
