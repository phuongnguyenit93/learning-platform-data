# Publish, Delivery, ACK, and Redelivery Rates

> **Chapter:** Observability  
> **Context:** RabbitMQ, Spring AMQP, Management UI, HTTP API, Prometheus, and Grafana.

## 1. Problem Statement and Objectives

An order system reports a `publish rate` of 1,000 messages/s, `delivery rate` of 1,500 deliveries/s, `ack rate` of 920/s, and `redelivery rate` of 500/s. The queue shows `Ready=0` while `Unacked=5000`. Is the system definitely healthy? **No.** Consumers may be receiving far more messages than they can handle, looping on retries, or disconnecting after taking deliveries.

The goal of this lesson is to distinguish the rates of **publisher sending**, **broker delivering**, **consumer acknowledging**, and **broker redelivering**, interpret queue states accurately, and design alerts that do not rely on a single number. Examples use RabbitMQ AMQP 0-9-1, Java, and Spring AMQP.

After this lesson, learners should be able to:

- Explain how `publish`, `deliver`, `deliver_get`, `ack`, `redeliver`, and `confirm` differ.
- Read charts in the RabbitMQ Management UI and query the HTTP API and Prometheus.
- Write `rate`/`increase` queries properly for counters and backlog charts properly for gauges.
- Spot fanout, unACKed consumers, poison-message loops, backlogs, and prefetch limits.
- Correlate RabbitMQ metrics with successful business event counts in the application.

## 2. Which Stages Does a Message Pass Through?

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| EX{{"Exchange"}}
    EX -->|"binding"| Q[("Queue")]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"basic.ack"| Q
    C -->|"basic.nack requeue=true"| Q
    Q -. "redelivered if requeued" .-> C
    EX -. "publisher confirm" .-> P
```

Four events to distinguish:

| Event | Meaning | What Does It NOT Prove? |
| --- | --- | --- |
| `basic.publish` | Publisher sends a message to an exchange | That the message entered a queue or was processed by a consumer |
| `basic.deliver` or `basic.get` | Broker dispatches a delivery to a client | That business work has completed |
| Consumer `basic.ack` | Client acknowledges a delivery on a channel | Publisher confirm, or DB commit if ACKed too early |
| `redelivered=true` | Message was previously delivered and requeued | That the business event was definitely processed earlier |

**Publisher confirm `basic.ack` and consumer `basic.ack` share the same protocol method name but differ in channel and responsibility.** A producer receiving a confirm does not mean a consumer has ACKed.

## 3. Publish Rate and Routing

`Publish in` counts publishes entering an exchange; `publish out` reflects messages routed out to queues. A single publish can produce copies across multiple fanout/topic queues.

```text
Publisher -> fanout exchange -> queue.shipping
                           -> queue.billing
                           -> queue.analytics

100 publishes in one second
  publish in  = 100/s
  publish out = 300 enqueues/s when all three bindings match
```

Thus **`publish out` exceeding `publish in` is not automatically an error duplicate**. Conversely, publishing to an exchange with no matching binding can still receive a publisher confirm ACK without entering any queue. To observe unroutable messages, use `mandatory=true`, publisher returns, and unroutable counters.

Always compare metrics at the **same scope**: exchange, queue, channel, vhost, or cluster. Do not divide cluster-wide publishes by a single queue's ACKs and conclude the system is under-processing.

## 4. Delivery Rate and Redelivery as a Subset

RabbitMQ distinguishes push consumers (`basic.consume`, `@RabbitListener`) from polling (`basic.get`, `RabbitTemplate.receive`). Per HTTP API `message_stats`:

| Counter | Definition |
| --- | --- |
| `deliver` | Push delivery when the consumer requires ACK |
| `deliver_no_ack` | Push delivery not awaiting ACK |
| `get` | `basic.get` requiring ACK |
| `get_no_ack` | `basic.get` not awaiting ACK |
| `deliver_get` | Sum of the four groups above |
| `redeliver` | **Subset** of deliveries carrying the `redelivered` flag |

**Never add `deliver_get + redeliver`.** A message NACKed/requeued twice and ACKed on the third attempt generates three deliveries, two redeliveries, and one ACK—yet still represents **one** business event.

Redelivery can stem from NACK requeue, consumer disconnect before ACK, or listener failures. `redelivered=false` does not prove the application has never seen **another message with the same `eventId`**, because a producer can publish duplicates. Consumers need business-layer idempotency.

## 5. ACK Rate: Broker Progress Does Not Guarantee Business Outcome

With manual consumer acknowledgement, the broker keeps a delivery in the `unacked` state until it receives an acknowledgement or the channel closes.

| Mechanism | Behavior |
| --- | --- |
| `basic.ack(tag, false)` | Acknowledges a single delivery |
| `basic.ack(tag, true)` | Acknowledges multiple deliveries up to that tag on the channel |
| `basic.nack(tag, false, true)` | Rejects and requests requeue |
| `basic.nack(tag, false, false)` | Rejects without requeue; may dead-letter if DLX is configured |
| `basic.reject(tag, false)` | Rejects a single delivery without requeue |
| No-ack (`autoAck=true`) | Broker does not wait for the consumer to send ACK |

In Spring AMQP, `AcknowledgeMode.AUTO` means **the container sends ACK/NACK** after the listener finishes or throws an exception. It is **not** AMQP `autoAck=true`. `AcknowledgeMode.MANUAL` delegates acknowledgement to application code; `AcknowledgeMode.NONE` is the mode that omits per-delivery ACKs.

Distinguish **number of ACK frames** from **acknowledged deliveries**: one `basic.ack(multiple=true)` can confirm many deliveries. In RabbitMQ, `messages acked` metrics reflect delivery acknowledgement activity, not Java method call counts.

ACKs can lag behind deliveries due to processing time, prefetch, and batching. Therefore `ACK rate < delivery rate` over a few seconds is **not enough** to conclude an error.

For instance, an app might ACK a message **before** writing to the DB and then crash: RabbitMQ received the ACK, yet business work never completed. Conversely, the DB may commit while the ACK is lost on connection drop, triggering **redelivery**. Hence you need an idempotent consumer and an application-level `business_processed_success_total` metric.

## 6. Reading Ready, Unacked, and Consumers Together with Rates

```text
messages_ready   = messages waiting to be delivered
messages_unacked = messages delivered, awaiting consumer ACK
messages         = messages_ready + messages_unacked
consumers        = consumers currently registered on the queue
```

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Ready rising, delivery low | Missing consumers, consumers not receiving, prefetch blocked | Consumer count, connection, listener |
| Ready low, Unacked high, ACK low | Consumers holding many deliveries, slow or hung | DB latency, thread pool, prefetch |
| Publish high, ACK high, Ready stable | Possibly keeping up **on the measured queue** | End-to-end latency, DLQ |
| Publish low, delivery high | Consumers draining backlog or heavy redeliveries | Ready slope, redelivery rate |
| Delivery high, redelivery high, ACK low | Retry loop, poison message, connection churn | NACKs, exceptions, reconnect logs |
| Consumers=0 and Ready rising | Listener not running or disconnected | Deployments, Spring container, network |
| Ready=0, Unacked=0, publish rising | Possibly routed to another queue or unroutable | Exchange publish out, bindings, returns |
| Ready=0, Unacked=0, ACK rising | Consumers processing fast during sample window | Do not assume this is an error |

For a single queue with no TTL, no overflow, no dead-lettering, and every message eventually ACKed, backlog change is **approximately**:

```text
delta_backlog ~= incoming_enqueues - successful_removals
```

However, once `no-ack`, `basic.get`, fanout, TTL, DLX, requeues, or different queue types are involved, **do not use a simple formula for exact reconciliation**. Measure queue depth directly and account for every path by which messages leave a queue without consumer ACKs.

## 7. Reading Redelivery Rate and Redelivery Ratio

A message delivered three times by the broker (two requeues, one final ACK) increments `delivery` by three and `redeliver` by two. Redelivery rate becomes worth investigating especially when paired with:

- Rising consumer exceptions, timeouts, or frequent disconnects.
- Falling ACK rate and rising processing duration.
- Queue depth failing to drain despite a high delivery rate.
- DLQ receiving no errors while the consumer always sets `requeue=true`.

You can compute:

```text
redelivery_ratio = redelivery_rate / total_delivery_rate
```

This is the ratio of **redelivered attempts**, not the percentage of failed business events. On a low-traffic queue, 1 redelivery out of 2 deliveries yields a high ratio despite minor impact; include a minimum throughput condition and baseline.

**Note especially:** the redelivered flag is metadata **attached by the broker to a delivery**. It will not catch duplicates caused by a producer retrying the same event ID; add a dedup/inbox table keyed by `eventId`. When messages land in a DLQ and are later republished to another queue, analysis must also inspect traces and business IDs rather than inferring full history from the redelivered flag.

## 8. RabbitMQ Management UI and HTTP API

The Management Plugin displays rates on Overview, Queues, Exchanges, Channels, and Vhosts. Common endpoints:

| Scope | HTTP API | Key Fields to Inspect |
| --- | --- | --- |
| Cluster overview | `GET /api/overview` | `message_stats`, `queue_totals` |
| Single queue | `GET /api/queues/{vhost}/{qname}` | `messages_ready`, `messages_unacknowledged`, `consumers`, `message_stats.*` |
| Single exchange | `GET /api/exchanges/{vhost}/{name}` | `publish_in`, `publish_out`, `confirm`, unroutable |
| Vhost | `GET /api/vhosts/{name}` | Message stats, queue totals if present |
| Channels | `GET /api/channels` | Channel activity, prefetch, unacked |

**Illustrative** JSON example (not live command output):

```json
{
  "name": "obs.orders",
  "vhost": "/",
  "messages_ready": 42,
  "messages_unacknowledged": 8,
  "consumers": 2,
  "message_stats": {
    "publish": 320,
    "publish_details": {"rate": 15.2},
    "deliver_get": 355,
    "deliver_get_details": {"rate": 18.4},
    "redeliver": 35,
    "redeliver_details": {"rate": 2.1}
  }
}
```

Distinguish:

- `message_stats.publish` is a counter, **not messages/s**.
- `message_stats.publish_details.rate` is the rate measured over the sampling interval.
- `messages_ready` is a **point-in-time gauge**.
- Fields with no activity yet may be **omitted from the JSON**; do not hard-parse and treat missing fields as errors.
- Default vhost `/` in the HTTP API must be URL-encoded as `%2F`.

Local lab practice with the `guest` account on localhost only:

```bash
# curl -u guest prompts interactively for the password.
curl --fail --silent --show-error -u guest \
  http://127.0.0.1:15672/api/overview

curl --fail --silent --show-error -u guest \
  http://127.0.0.1:15672/api/queues/%2F/obs.orders
```

The Management Plugin typically collects stats every **5 seconds** per `collect_statistics_interval`. The `management.rates_mode` settings are:

- `basic` (default) for basic rates.
- `detailed` for per channel–exchange–queue rates, which can add substantial overhead.
- `none` disables rates; **missing charts do not prove traffic is zero**.

For multi-day/week retention and alerting, prefer Prometheus over continuously polling thousands of objects via HTTP API. The Management API and ports `15672/15671` are administrative surfaces requiring TLS and appropriate network ACLs.

## 9. Prometheus: Counters vs. Gauges

Prometheus scrapes periodically; distinguish two key metric types:

| Type | Examples | How to Query |
| --- | --- | --- |
| Counter | `*_total` for publish, delivery, ACK, redelivery | `rate(metric[5m])`, `increase(metric[5m])` |
| Gauge | `messages_ready`, `messages_unacked`, `consumers` | Current value, `delta`, `deriv`, `avg_over_time` |
| Application histogram/timer | Processing duration | `histogram_quantile` when buckets are configured |

**Never use `rate(messages_ready[5m])`.** Ready is a gauge that rises and falls, whereas `rate()` is for counters and adjusts for counter resets.

With a 15-second scrape interval, a `[5m]` window usually provides enough samples for smoother rates than `[15s]`. Overly long windows can mask bursts; keep an additional `[1m]` panel when investigating spikes, without treating a brief point as proof of a sustained outage.

A disappearing metric may be **absent** because the exporter has not collected that family, there is no activity, or scraping failed; never automatically treat absent as 0.

## 10. RabbitMQ Prometheus Plugin and Endpoints

Enable the plugin on **every node you need to scrape**:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics -s listeners
```

Endpoints usually listen on `15692`:

| Endpoint | Characteristics | Usage |
| --- | --- | --- |
| `/metrics` | Default aggregated, fewer series, lightweight | Node health overview |
| `/metrics/per-object` | Emits per-object metrics; can be very expensive on RAM/CPU | Small clusters or controlled troubleshooting |
| `/metrics/detailed` | Select needed `family`, `vhost`, `queue`; `rabbitmq_detailed_` prefix | Per-queue/exchange rates |

Relevant families:

- `queue_coarse_metrics`: `messages_ready`, `messages_unacked`, total queue depth.
- `queue_delivery_metrics`: push delivery, polling, ACK, and redelivery.
- `queue_consumer_count`: consumer counts.
- `exchange_metrics`: publish, confirms, unroutable.
- `queue_exchange_metrics`: publishes into a queue per exchange–queue pair.

`/metrics/detailed` **returns none of these families if `family` is omitted**. Lab example:

```bash
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&family=queue_consumer_count&vhost=%2F"
```

Protect the metrics port inside a private network. For cluster monitoring, scrape all nodes rather than silently relying on one node as representative. When aggregating, distinguish **node-local** metrics from **cluster-wide** metrics to avoid double-counting.

## 11. Detailed RabbitMQ Metrics: Pick the Exact Names

Per `rabbitmq_prometheus` documentation, enabling `exchange_metrics` exposes:

| Counter | Meaning |
| --- | --- |
| `rabbitmq_detailed_exchange_messages_published_total` | Total publishes entering the exchange |
| `rabbitmq_detailed_exchange_messages_confirmed_total` | Total publishes confirmed by the broker |
| `rabbitmq_detailed_exchange_messages_unroutable_returned_total` | Mandatory unroutable messages returned to publisher |
| `rabbitmq_detailed_exchange_messages_unroutable_dropped_total` | Non-mandatory unroutable messages dropped |

With `queue_delivery_metrics`:

| Counter | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Push deliveries **requiring ACK** |
| `rabbitmq_detailed_queue_messages_delivered_total` | Push deliveries **not awaiting ACK** |
| `rabbitmq_detailed_queue_get_ack_total` | `basic.get` with ACK |
| `rabbitmq_detailed_queue_get_total` | `basic.get` without ACK |
| `rabbitmq_detailed_queue_messages_acked_total` | Deliveries ACKed by consumers |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Deliveries carrying the `redelivered` flag |

**Critical trap:** `rabbitmq_detailed_queue_messages_delivered_total` is **not** "the sum of all deliveries" despite its deceptive name. In this family it represents **no-ack** push deliveries. To count total deliveries, combine both push counters and both get counters. `messages_redelivered_total` is already included within those delivery counters.

Core gauges:

| Gauge | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Messages delivered, awaiting ACK |
| `rabbitmq_detailed_queue_messages` | Sum Ready + Unacked |
| `rabbitmq_detailed_queue_consumers` | Registered consumer count |

To see publishes entering each queue by exchange, select `queue_exchange_metrics` and use `rabbitmq_detailed_queue_exchange_messages_published_total`. This metric has queue–exchange dimensionality and creates extra series; collect it only when analyzing routing/fanout.

**Distinguish sources:** the names above belong to `/metrics/detailed`. The regular `/metrics` endpoint uses different prefixes and aggregation; always verify your running exporter's output before copying queries into a dashboard.

## 12. PromQL Examples: Rates and Backlogs

The queries below assume Prometheus scrapes `/metrics/detailed` on the nodes hosting the relevant queues, and that `vhost`, `queue`, or `exchange` labels are present. Verify label names and series cardinality in Prometheus Explore in your actual deployment.

### 12.1. Exchange Publish Rate

```promql
sum by (vhost, exchange) (
  rate(rabbitmq_detailed_exchange_messages_published_total[5m])
)
```

This measures **publishes into the exchange**, not total deliveries to consumers.

### 12.2. Queue Delivery Rate — Push and Polling

```promql
sum by (vhost, queue) (
  rate({
    __name__=~"rabbitmq_detailed_queue_messages_delivered_ack_total|rabbitmq_detailed_queue_messages_delivered_total|rabbitmq_detailed_queue_get_ack_total|rabbitmq_detailed_queue_get_total"
  }[5m])
)
```

This query uses `__name__` to select all four counters and `sum` to roll them up per queue. When using only `@RabbitListener` in ACK-required mode, you can query individually:

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_delivered_ack_total[5m])
)
```

### 12.3. ACK Rate

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

### 12.4. Redelivery Rate

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

### 12.5. Redelivery Ratio — For Push Consumers Requiring ACK

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
/
clamp_min(
  sum by (vhost, queue) (
    rate(rabbitmq_detailed_queue_messages_delivered_ack_total[5m])
  ),
  0.001
)
```

**Usage condition:** the denominator above is accurate only when the queue uses **push deliveries requiring ACK**, with no `basic.get` or no-ack push consumers. If multiple modes are active, the denominator must be the **sum of all four delivery groups** from section 12.2. With zero traffic, `clamp_min` merely prevents division by zero rather than producing a meaningful ratio; include a minimum delivery rate condition in alerts.

### 12.6. Ready, Unacked, and Consumer Count

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_unacked
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_consumers
)
```

**Avoiding double-counting:** when scraping an entire cluster, understand which node reports a queue/replica and whether a metric is cluster-wide. **Cluster-wide** metrics repeated on every node must never be blindly summed. For queue metrics, verify `instance`/`node` labels and collector behavior before aggregating.

### 12.7. Unroutable Rate

Use a metric-name regex selector so the vector is not dropped if one of the two series has not been emitted yet:

```promql
sum by (vhost, exchange) (
  rate({
    __name__=~"rabbitmq_detailed_exchange_messages_unroutable_returned_total|rabbitmq_detailed_exchange_messages_unroutable_dropped_total"
  }[5m])
)
```

Unroutable means the exchange could not route to **any** queue (aside from an alternate exchange if configured); it does not detect missing one of three expected target queues.

## 13. Prometheus Scrape Configuration for a Cluster

Illustrative example collecting overview and detailed families from three nodes for vhost `production`:

```yaml
scrape_configs:
  - job_name: rabbitmq-overview
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - rabbit-a.internal.example:15692
          - rabbit-b.internal.example:15692
          - rabbit-c.internal.example:15692

  - job_name: rabbitmq-queue-rates
    scrape_interval: 30s
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_delivery_metrics
        - queue_consumer_count
        - exchange_metrics
      vhost:
        - production
      queue:
        - '^orders\.'
    static_configs:
      - targets:
          - rabbit-a.internal.example:15692
          - rabbit-b.internal.example:15692
          - rabbit-c.internal.example:15692
```

**Notes:** `family` accepts multiple values; `vhost` can take multiple values; `queue` is a regex filtering queue-related metrics and **does not** filter `exchange_metrics`. In clusters with many queues/exchanges, select only truly needed families to avoid generating huge series counts. Allow Prometheus access to `15692` only over a private network or configured TLS endpoint.

### 13.1. Cardinality Cost and How to Reduce It

- Aggregated `/metrics` suffices for many overview dashboards.
- `/metrics/per-object` can be very expensive with thousands of queues/channels; do not enable indiscriminately on large clusters.
- `/metrics/detailed` with family/vhost/queue filters is far more efficient when dashboards only need Ready/ACK/Redelivery.
- Never place `eventId`, `orderId`, `correlationId`, email, or payloads into Prometheus labels. Those belong in logs/traces and cause extreme cardinality.
- Monitor `scrape_duration_seconds`, `up`, series count, and RabbitMQ/Prometheus resource usage after modifying scrape jobs.

## 14. Lab on an Isolated RabbitMQ Broker

On a laptop or CI environment with Docker, run a standalone broker publishing ports only to the loopback interface:

```bash
docker run -d --name rabbit-obs-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -p 127.0.0.1:15692:15692 \
  rabbitmq:4-management

docker exec rabbit-obs-lab rabbitmq-plugins enable rabbitmq_prometheus
docker exec rabbit-obs-lab rabbitmq-diagnostics -s listeners
```

UI: `http://127.0.0.1:15672`. Prometheus: `http://127.0.0.1:15692/metrics` once the listener is enabled. Default `guest/guest` credentials are **for local labs only**—never use them on a public broker.

```bash
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2F"
```

Next, use Spring Boot with the AMQP dependency (and test starter if writing integration tests). For Spring Boot 3.5 you can use:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

If your project already uses Spring Boot 4.x, choose the RabbitMQ AMQP 0-9-1 starter matching your BOM/version instead of mixing artifacts across major lines.

### 14.1. Creating a Direct Exchange and a Queue

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObsTopology {
    public static final String EXCHANGE = "obs.events";
    public static final String QUEUE = "obs.orders";
    public static final String KEY = "orders.created";

    @Bean
    DirectExchange obsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue obsQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding obsBinding(Queue obsQueue, DirectExchange obsExchange) {
        return BindingBuilder.bind(obsQueue)
                .to(obsExchange).with(KEY);
    }
}
```

Because there is a single binding and a single queue, comparing publish vs. ACK is simpler than with fanout. `RabbitAdmin` can auto-declare topology beans when Spring establishes a connection, provided the user has appropriate permissions.

### 14.2. Spring Boot Configuration for the Lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 1
        default-requeue-rejected: false
```

`prefetch=5` caps deliveries awaiting ACK on the consumer, **not** max queue depth. `acknowledge-mode: manual` lets the example decide explicitly when to ACK and NACK.

### 14.3. Publisher Attaching an Event ID

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObsPublisher {
    private final RabbitTemplate template;

    public ObsPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String send(String payload) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
                ObsTopology.EXCHANGE,
                ObsTopology.KEY,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
        return eventId;
    }
}
```

`convertAndSend` dispatches messages to generate lab traffic; this code **does not await publisher confirms**. Production requires `CorrelationData`/confirm callbacks, handling publisher returns, and an outbox where durability demands it. Keep a stable `eventId` across retries of the same event rather than generating a new ID on every resend.

### 14.4. Consumer NACKing Exactly Once to Observe Redelivery

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObsConsumer {
    private final Set<String> nackedOnce = ConcurrentHashMap.newKeySet();

    @RabbitListener(queues = ObsTopology.QUEUE, ackMode = "MANUAL")
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();
        boolean redelivered = message.getMessageProperties().isRedelivered();

        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // LAB ONLY: intentionally NACK the first delivery of events prefixed with retry-once.
        if (payload.startsWith("retry-once:")
                && eventId != null && nackedOnce.add(eventId)) {
            channel.basicNack(tag, false, true);
            return;
        }

        System.out.printf(
                "Processed eventId=%s redelivered=%s%n",
                eventId, redelivered);

        // Production: commit business transaction before ACK.
        channel.basicAck(tag, false);
    }
}
```

Expected behavior: normal messages are delivered once and ACKed. A `retry-once:order-42` message receives one NACK with `requeue=true`, then is redelivered with `redelivered=true` and ACKed. Redelivery and delivery counters increment, while ACK increments only upon final confirmation.

**Never use an in-memory `nackedOnce` mechanism in production.** A restart between attempts loses state and causes an infinite NACK loop. Use bounded retry/backoff/DLQ, durable idempotency, and inspect `x-death` and quorum queue delivery limits where appropriate.

## 15. Generating Test Data and Reconciling Metrics

You can trigger the sample with an `ApplicationRunner` active only under profile `obs-demo`, avoiding automatic test publishes on production startups.

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("obs-demo")
public class ObsLabRunner {
    @Bean
    ApplicationRunner publishLabMessages(ObsPublisher publisher) {
        return args -> {
            for (int i = 0; i < 40; i++) {
                publisher.send("ok:order-" + i);
            }

            for (int i = 0; i < 10; i++) {
                publisher.send("retry-once:order-" + i);
            }
        };
    }
}
```

Run the Spring Boot app with profile `obs-demo` against the **lab** RabbitMQ broker. This run creates 50 business messages: 40 processed once and 10 NACKed/requeued exactly once (while `nackedOnce` stays in RAM).

Expected totals once all finish processing:

```text
Publishes into exchange obs.events = 50
New enqueues into queue obs.orders = 50
Total deliveries                   = 60
Redeliveries                       = 10
ACKed deliveries                   = 50
Final Ready and Unacked            = 0
```

These are **theoretical demo results under ideal conditions**, not guaranteed live run output. Restarts, timeouts, other consumers, or pre-existing backlog will alter numbers. If messages are sent too quickly, Management UI rate charts may smooth out or miss brief bursts between samples. Compare before/after counter diffs or `increase` over a sufficiently long window to verify.

A log entry showing `redelivered=true` does not itself prove whether the previous attempt wrote a DB side effect; that is why event IDs and idempotent processing are essential.

### 15.1. Measuring via HTTP API

```bash
# Fetch lab queue info before/after sending and compare counters.
curl --fail --silent --show-error -u guest \
  http://127.0.0.1:15672/api/queues/%2F/obs.orders

# Export counters from detailed endpoint for periodic Prometheus scraping.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_delivery_metrics&family=queue_coarse_metrics&vhost=%2F"
```

**Never call `RabbitTemplate.receiveAndConvert` on a business queue just to "peek at metrics"**: it consumes real messages. Use UI/API/metrics to observe rather than polling messages in production.

## 16. Seven Hands-On Scenarios for Reading Message Rates

Run these exercises **on a test broker**, using dedicated queues or properly owned reset environments. Never purge or delete queues in other environments.

### A. Producer Has Traffic While Consumer Is Stopped

1. Stop the test listener while keeping the `obs.orders` topology.
2. Publish 100 messages and record start/end timestamps.
3. Observe exchange publish rate rise, `Ready` rise, and consumer count equal 0.
4. Start the listener, and watch delivery/ACK rise and backlog drain.
5. Explain why `Ready` differs from `Unacked`.

**Pass criterion:** never equate publisher success with consumer success.

### B. Slow Consumer with Finite Prefetch

1. In the **lab**, simulate a consumer taking 300 ms per message.
2. Keep `prefetch=5` and `concurrency=1`.
3. Send a burst of 100 messages.
4. Observe `Unacked` approach prefetch while `Ready` grows.
5. Measure application latency and test `concurrency=2` after verifying the downstream DB can handle it.

**Pass criterion:** clearly explain that prefetch limits in-flight deliveries, is not a queue, and cannot directly create throughput if the DB is the bottleneck.

### C. Single NACK Requeue

1. Send message `retry-once:order-42`.
2. Observe the consumer NACK and then ACK on the next attempt.
3. Verify the redelivery counter increments by 1 and the delivery counter by 2.
4. Verify only one business event ID exists.
5. Compute the redelivery ratio on the **right queue** and window.

**Pass criterion:** never add redelivery on top of the second delivery.

### D. Continuous Requeue Error Loop

1. Use a **dedicated test consumer** that intentionally NACKs `requeue=true` forever on a poison message.
2. Watch delivery/redelivery spike while ACK stays near 0.
3. Stop the test immediately once sufficient observation data is captured to avoid prolonged load.
4. Replace the logic with backoff, bounded retries, and a DLQ.

**Pass criterion:** distinguish "many delivery attempts" from "many business outcomes."

### E. Fanout Creating Multiple Enqueues Per Publish

1. Create a test fanout exchange with three separate queues.
2. Publish 100 events with explicit IDs.
3. Count `publish in` at the exchange and enqueues at each queue.
4. Explain why 100 publishes produce 300 messages across three queues.
5. Avoid comparing one queue's ACKs against total exchange `publish out`.

**Pass criterion:** verify scope before comparing rates.

### F. Unroutable Message

1. Create a test direct exchange with only binding `orders.created`.
2. Publish with key `orders.unknown` and `mandatory=true`.
3. Observe publisher return, confirm, and unroutable metrics.
4. Verify no queue received the message even though a confirm ACK may arrive.
5. Distinguish `publish in` from `publish out`.

**Pass criterion:** know how to use publisher returns to catch misrouting.

### G. Connection Loss Before ACK

1. On the test broker, let a consumer receive a message without ACKing.
2. Intentionally disconnect the **test consumer** without affecting shared clusters.
3. Restart the consumer and observe the message being redelivered.
4. Inspect the `redelivered` flag, rate, and idempotent handling.
5. Note that redelivery aids recovery but does not guarantee exactly-once.

**Pass criterion:** diagnose redeliveries after network failure without deleting queues to "fix" errors.

## 17. Designing Dashboards Around Operational Questions

An effective dashboard provides drill-down from cluster → vhost → exchange → queue → consumer application.

| Panel | Key Metric | Question |
| --- | --- | --- |
| Publish in/s | Exchange published counter | Is the producer emitting events? |
| Confirm/return/s | Confirm, unroutable returned/dropped | Is the broker accepting and routing them? |
| Enqueue to queue/s | Queue-exchange published counter | Which queue is receiving traffic? |
| Delivery/s | Push delivery + basic.get | How many deliveries is the broker dispatching? |
| Consumer ACK/s | Queue acked counter | How many are consumers acknowledging? |
| Redelivery/s and ratio | Queue redelivered counter | Is there a retry loop or reconnect churn? |
| Ready/Unacked | Queue gauges | Is the bottleneck before or after delivery? |
| Consumers and capacity | Consumer count and capacity | Are listeners active? |
| Processing p95/p99 | Application timer | Is DB/downstream or the broker the bottleneck? |
| DLQ length/ingress | DLQ metrics | Are errors isolated or silently piling up? |
| Broker alarms | Memory/disk/connection metrics | Is the broker under backpressure or resource starvation? |

**Example:** an ACK rate of 500/s is good if enqueue is 300/s and draining backlog, yet bad if enqueue is 1,200/s and Ready climbs steadily. Never draw conclusions from a single panel.

Beyond throughput, monitor **queue waiting time** and **end-to-end latency** (from event occurrence to business commit). Low queue depth does not guarantee low p99 latency. For streams, consumer offset lag/retention have different semantics from classic/quorum Ready/Unacked.

### 17.1. SLOs and Essential Context

For every critical queue, document metadata: owner, priority, business SLO, retry/DLQ policy, queue type, expected traffic, and processing time. A nightly batch queue showing rate 0 most of the day may be completely normal.

Overlay deployment markers, outages, traffic peaks, and DB latency on dashboards. That context helps distinguish a new regression from expected system fluctuations.

## 18. Designing Alerts That Avoid Noise

Instead of paging on a single static threshold, combine multiple sustained signals:

| Condition | Suggested Rule | First Action |
| --- | --- | --- |
| Consumers disappeared | Consumer count = 0 **and** Ready > 0 sustained | Check deployment, listener, connection |
| Sustained backlog growth | Ready growing for 10–15 min, ACKs trailing enqueues | Check processing, DB, downstream |
| Stalled consumer | Unacked near prefetch × consumers, ACK very low | Thread dump, DB latency, locks |
| Requeue loop | High redelivery rate/ratio **and** low business success | NACK policy, exceptions, retry/DLQ |
| Unroutable publishes | Unroutable returned/dropped rising | Exchange, bindings, routing key |
| Broker resource shortage | Memory/disk alarms, rising publish confirm latency | Quotas, disk, flow control |
| Producer stopped sending | Publish rate below business-hours baseline | Producer health, outbox, upstream |

**Practical thresholds need baselines**, minimum traffic volume, multi-sample windows, and a `for` clause. Never apply a blanket 10% redelivery rule to every queue: a queue with one message per day hits 100% if that single message redelivers once, which rarely warrants paging.

Low ACK rate can be normal in no-ack mode or idle periods. Always check semantics and business outcomes before alerting.

## 19. Spring AMQP Application Metrics: Business Success

RabbitMQ does not know whether a consumer committed a database transaction or succeeded on an API call. Using Micrometer, measure:

- Business `processed_total{result="success|failure"}`.
- Processing latency via Timer, separated by success/failure.
- Retry attempts, DLQ publishes, idempotent duplicate detections.
- Connection recoveries, listener exceptions, DB timeouts.

Simple instrumentation class example (for apps with the Micrometer dependency):

```java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderProcessingMetrics {
    private final MeterRegistry registry;

    public OrderProcessingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess(long elapsedNanos) {
        registry.counter(
                "app.rabbitmq.order.processed",
                "result", "success").increment();

        Timer.builder("app.rabbitmq.order.processing")
                .tag("result", "success")
                .register(registry)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void recordFailure() {
        registry.counter(
                "app.rabbitmq.order.processed",
                "result", "failure").increment();
    }
}
```

Capture `System.nanoTime()` before processing, record **success after the business transaction commits**, and record failure on error. Real instrumentation must avoid recording success and then throwing before ACK without idempotency. With Spring Boot Actuator and the Prometheus registry, these meters are exposed on the **application's** metrics endpoint, separate from the RabbitMQ broker exporter.

**Never place `messageId`, `eventId`, email, payload, or `orderId` into metric labels**, because nearly unique values create unbounded new time series. Use structured logs/traces with sensitive-data controls and propagate `traceparent`/`correlationId` to look up specific events.

Example application message envelope:

```json
{
  "eventId": "evt-2026-00042",
  "type": "order.created",
  "occurredAt": "2026-11-28T07:00:00Z",
  "orderId": "order-42"
}
```

`eventId` supports idempotency and tracing a business flow; it does **not** replace publisher confirms or consumer ACKs.

## 20. Troubleshooting Workflow from Rates to Root Cause

When users report "orders are slow," proceed in order:

1. **Establish scope:** cluster, vhost, queue, timeframe, consumer service, queue type.
2. **Publisher:** did `publish in` change? Are confirm latency, NACKs, or returns abnormal?
3. **Routing:** do `publish out`/queue enqueues match bindings/keys? Are there unroutable messages?
4. **Backlog:** how are Ready, Unacked, and consumer count changing?
5. **Delivery:** push or `basic.get`? Are redeliveries high?
6. **ACK:** did ACK rate drop? Check prefetch, batch size, and consumer latency.
7. **Application:** error logs, DB pool, external APIs, transactions, idempotency.
8. **Broker:** node/cluster health, quorum leader, memory/disk alarms, flow control.
9. **Controlled remediation:** fix code, add backoff/DLQ, optimize DB, scale consumers when downstream has capacity, tune prefetch.
10. **Confirm recovery:** Ready drains steadily, Unacked stabilizes, ACK/business success rises, latency/SLO recovers.

**Never purge queues or raise retries indefinitely just to make charts temporarily look clean.** Those actions destroy data or generate fresh load/duplicates while masking the root cause.

## 21. Common Interpretation Traps

| Mistake | Why Is It Wrong? | Correct Approach |
| --- | --- | --- |
| Comparing exchange publish against ACKs on one fanout queue | One publish can enter multiple queues | Match topology, scope, and queue |
| Adding redelivery to `deliver_get` | Redelivery is a subset of deliveries | `redelivery_ratio = redeliver/delivery` |
| Equating ACK with DB commit | App may ACK before committing | Measure business success and idempotency |
| Assuming ACK=0 means consumers are dead | Consumer may be running no-ack | Check no-ack deliveries and app metrics |
| Calling `rate()` on Ready/Unacked | Those are gauges, not counters | Use values, `delta`, `deriv`, and trends |
| Assuming Redelivery=0 means no duplicates | Producer may publish duplicate `eventId`s as new messages | Deduplicate by event ID |
| Assuming Ready=0 means queue is completely empty | Unacked can still be huge | Inspect both Ready and Unacked |
| Thinking `deliver_get` is push-only | Includes `basic.get` | Separate `deliver` from `get` |
| Scraping one node as the whole cluster | Many metrics are node-local | Scrape necessary nodes, check labels |
| Summing cluster-wide metrics across every node | Causes double/triple-counting | Separate node-local vs. cluster-wide metrics |
| Enabling unrestricted per-object stats | Huge cardinality and resource overhead | Use `/metrics/detailed` by family |
| Treating `metric absent = 0` | Exporter/family may not be enabled | Check `up`, scrape logs, config |
| Relying on a very short window | Bursts and counter resets add noise | Combine multiple windows + baseline |
| Empty queue while users see delays | Queue may be misrouted or downstream failing | Correlate exchange, app, and SLO |
| Putting `eventId` in metric labels | Unbounded cardinality explosion | Use access-controlled logs/traces |

## 22. Completion Criteria and Self-Check Questions

### Hands-On Criteria

Learners should demonstrate that they:

- Generated messages on a **test broker** and observed publish, delivery, ACK, and redelivery.
- Read `messages_ready`, `messages_unacknowledged`, and `message_stats.*` from UI/API.
- Distinguished publisher ACKs from consumer ACKs, and Spring `AUTO` from AMQP no-ack.
- Enabled the Prometheus plugin and selected `queue_delivery_metrics` and `queue_coarse_metrics`.
- Wrote `rate()` queries for publish, delivery, ACK, and redelivery without applying `rate()` to Ready.
- Interpreted scenarios where Ready rises, Unacked rises, or redelivery rises.
- Proposed alerts conditioned on baselines, minimum throughput, and sustained duration.
- Linked broker metrics to successful application-side business transactions.

### Self-Check Questions

1. Does an exchange's publish rate always equal the ingress rate of a single queue? Why or why not?
2. With fanout to three queues, how many enqueues can 100 publishes create?
3. Which counters make up `deliver_get`?
4. Is `redeliver` an additive counter on top of deliveries or a subset?
5. A message NACKed/requeued twice and then ACKed creates how many deliveries, redeliveries, and ACKs?
6. Why can ACK rate be lower than delivery rate even while consumers are healthy?
7. Is Spring `AcknowledgeMode.AUTO` equivalent to AMQP `autoAck=true`?
8. Can a no-ack consumer process messages when the ACK rate is 0?
9. What does Ready=0 with a very high Unacked suggest?
10. Does delivery rate exceeding publish rate prove a duplicate bug?
11. Why doesn't `redelivery=0` guarantee zero business duplicates?
12. Does a publisher confirm ACK guarantee a consumer ACK?
13. Why shouldn't you use `rate(messages_ready[5m])`?
14. How do Management `message_stats.publish` and `publish_details.rate` differ?
15. How do `/metrics`, `/metrics/per-object`, and `/metrics/detailed` differ in cardinality?
16. Which Prometheus metric counts consumer ACKs per queue?
17. Which metric counts redeliveries, and what denominator is used for the ratio?
18. Why must you scrape every node and avoid summing repeated cluster-wide metrics?
19. Which counters reflect a consumer using `basic.get`?
20. Why do you need application-level metrics to verify successful business processing?
21. Which indicators distinguish a poison-message loop from a normal backlog?
22. Queue is empty while publishes keep climbing: where do you check routing/returns?
23. Why can an overly high prefetch create large Unacked counts without boosting throughput?
24. When is increasing concurrency sensible, and when should you optimize the DB first?
25. If there is no traffic, should the redelivery ratio trigger an alert?
26. Why is placing `eventId` in a Prometheus label dangerous?
27. What happens when a consumer ACKs before committing and then crashes?
28. Why should you monitor processing latency p95/p99 alongside ACK rate?
29. Why can changing TTL/DLX policies reduce backlog without raising ACKs?
30. Which metrics should improve together before declaring an incident resolved?

## References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management Plugin: Statistics Interval and Message Rates](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — HTTP API Reference: Message Statistics](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide: Redelivery and Duplicates](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queue Delivery Limits](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Consumer Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate and Publishing](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Prometheus — Query Functions: rate, increase, delta](https://prometheus.io/docs/prometheus/latest/querying/functions/)
