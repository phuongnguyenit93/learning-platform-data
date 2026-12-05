# Bounding Cardinality When Tagging by Queue or Customer

> **Chapter:** Observability  
> **Technologies:** Spring AMQP, RabbitMQ, Micrometer, Spring Boot Actuator, Prometheus, and Grafana  
> **Focus:** Controlling time series counts when metrics carry `queue`, `customerId`/`tenantId`, routing keys, or dynamic values; preserving critical operational signals without exhausting application, RabbitMQ, or monitoring resources.

## 1. Scenario: Adding One Helpful Label Overloads Monitoring

A SaaS platform uses Spring AMQP: `RabbitTemplate` sends events to an exchange, RabbitMQ routes them via bindings into queues, and `@RabbitListener` consumes them to update orders. Initially dashboards show only success rate, errors, latency, and queue backlog. To answer "which customer is causing the load?", a developer adds `customerId` to every metric. Another team creates one queue per customer (`orders.tenant-12345`) and enables all RabbitMQ per-queue metrics.

The application keeps processing messages, yet Prometheus starts consuming excessive memory/storage, Grafana queries crawl, scrapes slow down or get rejected, and dashboards become unreadable. Crucially: **the problem is not necessarily high message volume**, but **too many distinct label-value combinations**.

Core principles of this lesson:

- **Metrics** suit *small, stable, predictable* label sets; use them for rates, latency, SLOs, and aggregate alerts.
- **Traces** suit analyzing one message/operation journey; IDs can be high-cardinality because they are governed by **sampling, retention, and access control**.
- **Logs/event audits** suit looking up specific `messageId`, `operationId`, or `customerId` values with filtered queries and security policies rather than turning those IDs into metric labels.
- **RabbitMQ broker metrics** and **Spring AMQP application metrics** are two independent sources; cardinality must be bounded on **both sides**.

After this lesson, you will be able to estimate cardinality, spot dangerous labels in listener/template and queue metrics, write `MeterFilter` rules to cap time series, design metrics with bounded customer segments, configure selective RabbitMQ scraping, and test guardrails before deployment.

## 2. What Is Cardinality? Do Not Confuse It with Message Volume

Prometheus stores one time series per unique combination of **metric name + all label keys and values**. Within the same metric:

```prometheus
app_amqp_delivery_attempts_total{service="orders",outcome="success",tier="premium"} 1500
app_amqp_delivery_attempts_total{service="orders",outcome="failure",tier="premium"} 12
app_amqp_delivery_attempts_total{service="orders",outcome="success",tier="standard"} 8400
```

Those three lines are **three time series**, even with the same metric name. Adding any unseen label value creates another series. `customerId=customer-42` is one value; `customerId=customer-43` is another. So are `queue=orders.tenant-42` and `queue=orders.tenant-43`.

In a worst-case estimate:

\[
N_{\mathrm{series}} \approx N_{\mathrm{queue}}\times N_{\mathrm{tenant}}\times N_{\mathrm{outcome}}\times N_{\mathrm{instance}}\times N_{\mathrm{metric\ variants}}
\]

Suppose there are **300 dynamic queues**, **400 customers**, **2 outcomes**, and **3 instances**; a histogram adds **10 buckets plus `_sum`/`_count`** (12 variants). If *every* combination occurs, it can reach:

\[
300 \times 400 \times 2 \times 3 \times 12 = 8{,}640{,}000\ \text{time series}
\]

This is an **illustrative upper bound**, not a RabbitMQ measurement or guaranteed outcome: if each queue serves only one tenant, real combinations are smaller. Still, across pod rollouts, clusters, zones, multiple metrics, and retention windows, active series and historical *churn* series can become huge. Cardinality counts **distinct label combinations created**, not messages per second.

### 2.1. Churn: Constantly Changing Labels Are Even Worse Than Merely Large Sets

Suppose every request creates a reply queue `amq.gen-*`, or every app restart creates an `AnonymousQueue` named `spring.gen-*`. Even after the old queue is deleted, series tagged with that queue name remain in the TSDB for the retention window while new queues spawn fresh series. With only 50 live queues at a time, a few thousand queues created and deleted per day still inflate total series written, index size, and read/write cost.

Time-varying labels such as `timestamp`, `messageId`, `correlationId`, `orderId`, `requestId`, URLs with IDs, or routing keys embedding tenant IDs are **unsuitable as metric labels**. Even hashing an identifier yields the same cardinality if every ID hashes to a distinct value.

### 2.2. Histograms Multiply Series Further

A `Timer` with only `count`/`sum` produces far fewer series than enabling percentile histograms with many buckets. With classic Prometheus histograms, every label set is multiplied across `_bucket{le="..."}`, `_count`, and `_sum`. Adding `tenantId` to a listener latency histogram is therefore much costlier than adding it to a counter. **Finalize labels before choosing buckets**; reserve SLO buckets for timers that genuinely need aggregated percentiles.

## 3. Classifying Labels: What Is Allowed and What Is Not?

A **label policy** is a contract between application and operations teams. Every label needs a query purpose, max value bound, generation mechanism, owner, and fallback behavior when unexpected values appear.

| Proposed label | Assessment | Appropriate usage |
| --- | --- | --- |
| `service`, `environment`, `region` | Typically **low** and stable. | Safe shared labels when lists are governed. |
| `operation` like `publish`, `consume`, `retry`, `dead_letter` | **Low** if fixed enum. | Useful for latency/error rate by operation. |
| `outcome` like `success`, `failure`, `duplicate` | **Low** if allowlisted. | Ideal for error-rate alerts. |
| `queue_class` like `orders`, `payments`, `notifications` | **Low** once taxonomy is fixed. | Recommended instead of tenant-suffixed queue names. |
| `queue` | **Conditional**. | Use only for small, static, quota-controlled queue sets; never for ephemeral/dynamic queues. |
| `listenerId` | **Conditional**. | Keep IDs stable per consumer group; never embed customer IDs in bean/listener names. |
| `routing_key` | **Conditional**. | Safe only if drawn from a finite list; dangerous when keys contain IDs. |
| `tenant_tier` (`free`, `standard`, `premium`, `other`) | **Low** after normalization/allowlist. | Answers segment SLOs without exposing real IDs. |
| `customerId`, `tenantId`, `orderId`, `messageId`, `correlationId` | **High / unbounded**. | Use in controlled logs, traces, or audit stores; **never as metric labels**. |
| `exception` | **Conditional**. | Use bounded error classes/families; never raw exception messages containing IDs. |
| `error_message`, `payload`, `sql`, parameterized `url` | **Unsuitable**. | Never put in metrics; both high cardinality and data-leak risk. |

**Limiting label count alone is not enough:** a metric with just 2 labels (`queue`, `customerId`) can still cause a series storm, whereas a metric with 5 small enum labels stays tiny. Control **value counts *and* their Cartesian product**.

## 4. Two-Layer Visibility: Spring AMQP and RabbitMQ Do Not Automatically Share a Label Budget

```mermaid
flowchart LR
    P["RabbitTemplate"] --> X["Exchange"]
    X --> Q[("Queue")]
    Q --> L["@RabbitListener"]
    P --> M1["Micrometer app metrics"]
    L --> M1
    Q --> M2["RabbitMQ Prometheus plugin"]
    M1 --> TS["Prometheus / TSDB"]
    M2 --> TS
    TS --> G["Grafana / alerts"]
    P -.-> OT["Traces & logs"]
    L -.-> OT
```

### 4.1. Legacy Listener Micrometer Timer

When using Spring AMQP AMQP 0-9-1 with Micrometer and a suitable `MeterRegistry`, the listener container can emit **`spring.rabbitmq.listener`** (Micrometer name before Prometheus normalization), with tags such as:

- `listenerId`: listener/container ID.
- `queue`: queue name or queue list depending on container/batch mode.
- `result`: `success` or `failure`.
- `exception`: e.g. `none` or `ListenerExecutionFailedException`.

If `@RabbitListener(id="orders-main", queues="orders.main")` uses a **static** queue, those tags stay stable. If every tenant gets a `@RabbitListener` or queue named `orders.tenant-<id>`, `queue` and sometimes `listenerId` grow without bound. `micrometerTags` can also misbehave if populated directly from customer IDs.

### 4.2. Modern Micrometer Observation Uses **Different Names and Tags**

In Spring AMQP 3.x/4.x, enabling **`observationEnabled`** on `RabbitTemplate` or listener container factories lets Observation manage timers and traces; the corresponding legacy Micrometer timers **do not run alongside** by default.

Per Spring AMQP's observation conventions, meters may be named `spring.rabbit.listener` and `spring.rabbit.template` (distinct from legacy `spring.rabbitmq.listener`). Typical low-cardinality keys include:

| Observation component | Metric | Labels to watch |
| --- | --- | --- |
| Listener | `spring.rabbit.listener` | `messaging.destination.name` (queue name), `spring.rabbit.listener.id`. |
| Template | `spring.rabbit.template` | `messaging.destination.name` (exchange), `messaging.rabbitmq.destination.routing_key`, `spring.rabbit.template.name`. |

**Common trap:** a producer calls `rabbitTemplate.convertAndSend("", "orders.tenant-" + tenantId, body)` on the default exchange. Even though the app added no custom `tenantId` tag, template Observation's **`messaging.rabbitmq.destination.routing_key`** can capture the entire dynamic queue name. On listeners, `messaging.destination.name` captures the dynamic queue name. Review **framework-generated tags too**, not only custom tags.

Depending on Spring AMQP version, Observation classes and conventions can name metrics/tags differently. Inspect **actual metrics exported by your running app** before writing `MeterFilter` policies against assumed names. Never enable both legacy timers and Observation in two configs and count the same operation twice.

### 4.3. Broker Exporter: Per-Object Queue Metrics Are Another Explosion Source

The `rabbitmq_prometheus` plugin serves `/metrics` **aggregated** by default: stats are rolled up by metric family instead of labeling every queue or connection individually. By contrast, `/metrics/per-object` emits **many metrics per resource**, costing both **RabbitMQ serialization CPU** and Prometheus memory/TSDB storage when queues are numerous. `/metrics/detailed` lets you select *only specific families/virtual hosts/queue regexes* you need.

**The right place to cut cardinality is at the source.** A Spring Boot `MeterFilter` **cannot control metrics** emitted by the RabbitMQ plugin in the broker process. Conversely, switching `/metrics/per-object` to `/metrics` **does not fix `customerId` labels** emitted by your Java app through Micrometer.

## 5. Anti-Pattern: One Queue and One Time Series Per Customer

Suppose a Spring AMQP producer uses the default exchange and per-tenant queue names:

```java
// NOT RECOMMENDED example to illustrate cardinality.
public void publishToTenant(RabbitTemplate template, String tenantId,
                            String payload) {
    String queueName = "orders.tenant-" + tenantId;
    template.convertAndSend("", queueName, payload);
}
```

On the broker, this can spawn thousands of `orders.tenant-...` queues. In the app, if timers/observations record raw `routing_key` or `queue`, series scale with tenants. If listeners or jobs create one bean/container per tenant, `listenerId` scales too. Using queue names for data partitioning is a separate **topology** choice with isolation/throughput trade-offs and queue lifecycle budgets. **Do not automatically mirror those per-tenant queue names into dimensions of every metric.**

### 5.1. Alternative Design When Per-Customer Queues Are Not Required

```text
                             orders.events (exchange)
                                     |
                         routing key: orders.created
                                     |
                            orders.created (queue)
                                     |
                       @RabbitListener - worker pool
                                     |
                         App handles tenantId inside the payload
```

One queue or a small set of queues by **work type** keeps queue counts stable. Events still carry `tenantId` for authorization, business routing, and tracing, while **metrics use only `queue_class=orders`, `tier=premium|standard|other`, `outcome=...`**. Keep `tenantId` out of metric labels. When per-tenant resource isolation is genuinely required, use deliberate vhost/queue/quota isolation and track per-tenant stats **in a dedicated audit/analytics store** instead of per-tenant histograms in shared Prometheus.

### 5.2. Do Not Treat Hashes as "Low-Cardinality Labels"

For example, `tenantHash = sha256(tenantId)` still yields **a distinct value per tenant**. Create **finite buckets** (`tier`, `plan`, `workload`, `bucket=00..15`) instead of unique identifiers. Hashing into 16 buckets only bounds cardinality if you truly **take `hash mod 16`** and accept aggregated data; buckets cannot pinpoint which exact tenant failed.

## 6. Spring AMQP Example: Metrics by Bounded Customer Tier

Suppose the app uses `spring-boot-starter-amqp`, `spring-boot-starter-actuator`, and a configured Micrometer/Prometheus backend, with static queue `orders.created` on the broker. We want to measure **processing attempts and processing duration** by tier and outcome. Only two bounded labels—`tier` and `outcome`—are used. Example with Spring Boot 3.x/4.x and standard Micrometer APIs:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersMetricsListener {
    private final MeterRegistry registry;
    private final OrderBusinessService business;

    public OrdersMetricsListener(MeterRegistry registry,
                                 OrderBusinessService business) {
        this.registry = registry;
        this.business = business;
    }

    @RabbitListener(id = "orders-created", queues = "orders.created")
    public void receive(Message message) {
        // This header is ONLY for metric bucketing, not authorization.
        String tier = allowedTier(message.getMessageProperties()
                .getHeaders().get("tenantTier"));
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            // Real service needs data transaction + idempotency by operationId.
            business.processIdempotently(message);
        }
        catch (RuntimeException ex) {
            outcome = "failure";
            throw ex; // Spring listener container handles retry/ack/DLQ.
        }
        finally {
            sample.stop(Timer.builder("app.amqp.orders.handler.duration")
                    .description("Duration of orders listener attempts")
                    .tags("tier", tier, "outcome", outcome)
                    .register(registry));

            registry.counter("app.amqp.orders.delivery.attempts",
                    "tier", tier, "outcome", outcome).increment();
        }
    }

    private static String allowedTier(Object rawValue) {
        if ("premium".equals(rawValue)) return "premium";
        if ("standard".equals(rawValue)) return "standard";
        if ("free".equals(rawValue)) return "free";
        return "other"; // Never create tags from unknown values.
    }
}
```

`OrderBusinessService` is an application-provided business service; this example focuses on instrumentation without implementing persistence. Even if a message sets `tenantTier="customer-123456"`, `allowedTier()` maps it to `other` **without spawning a new label**. In production, obtain tier from trusted metadata or validate it independently, because a producer header can be spoofed; **metric bucketing is not customer authorization**.

Distinguish **attempt counters** from **business success counters**: a listener re-running after redelivery increments attempts even if the idempotent service commits only once. That is accurate if the metric is named and interpreted as *delivery attempts*. To count unique business effects, increment a counter **only when the first commit succeeds** or measure from business tables—never infer paid order counts from `@RabbitListener` invocations.

### 6.1. Estimating Series in This Example

With `tier` in `{premium, standard, free, other}` and `outcome` in `{success, failure}`: at most **4 × 2 = 8 label combinations per metric** before fixed infrastructure labels like `service`/`instance`. With 10 histogram buckets plus `_count`/`_sum`, the histogram produces around `8 × 12 = 96` series per instance (depending on backend/version/config). That budget is predictable unlike scaling with tens of thousands of `customerId` values.

### 6.2. Dashboards and Alerts Do Not Need Customer Names

Load by tier, failure rates, and p95 latency by service/region suffice for most operational SLOs. When a tier degrades, jump from a sample trace to logs and query `operationId`/`customerId` in an **access-controlled** audit store to identify the affected tenant. Never create one Prometheus time series per customer just for drill-down convenience.

## 7. Setting Guardrails in Micrometer: Don't Wait Until Prometheus Dies

`MeterFilter` drops, rewrites tags on, or caps meters **inside the application**. It is a safety net behind clean low-cardinality tag design, not a license to keep an unbounded tagging scheme.

### 7.1. Stripping Dangerous ID Tags from All Metrics

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CardinalityGuardConfig {
    @Bean
    MeterFilter stripUnboundedIds() {
        return MeterFilter.ignoreTags(
                "customerId", "tenantId", "messageId", "correlationId");
    }
}
```

In Spring Boot with Micrometer auto-configuration, `MeterFilter` beans register automatically on the registry. `ignoreTags(...)` is a **lifesaver** when a legacy library accidentally attaches those tags; it is still better not to emit them at all. Tag names are **case- and format-sensitive**: `tenantId` differs from `tenant_id`, so inspect `/actuator/prometheus` directly.

### 7.2. Capping `queue` Values on Legacy Timers and Observation

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerQueueCardinalityCap {
    @Bean
    MeterFilter capLegacyListenerQueues() {
        return MeterFilter.maximumAllowableTags(
                "spring.rabbitmq.listener", "queue", 32, MeterFilter.deny());
    }

    @Bean
    MeterFilter capObservationDestinations() {
        return MeterFilter.maximumAllowableTags(
                "spring.rabbit.listener", "messaging.destination.name",
                32, MeterFilter.deny());
    }
}
```

The limit `32` is **a lab number only**, not a universal Spring/RabbitMQ default. Budget according to your workload. `maximumAllowableTags` rejects **new meters** whose tag values exceed the cap; it **does not fold excess values into `other`**, does not remove already-registered meters, and does not cap differently named metrics. Using `MeterFilter.deny()` unmonitored can **blind you to new queues** once the cap hits. Treat cap-breach events as configuration bugs that trigger alerts and get fixed at the source.

### 7.3. Normalizing Template-Emitted Routing Key Labels

```java
@Bean
MeterFilter normalizeObservedRoutingKeys() {
    return MeterFilter.replaceTagValues(
            "messaging.rabbitmq.destination.routing_key",
            raw -> switch (raw) {
                case "orders.created" -> "orders.created";
                case "payments.received" -> "payments.received";
                default -> "other";
            });
}
```

This example bean lives in a Spring `@Configuration` importing `MeterFilter`, using Java 17+. It **reduces metric label cardinality** without **changing the real routing key** used by RabbitMQ. The trade-off is that un-allowlisted keys collapse into `other`; decide whether losing per-key error visibility is acceptable. `replaceTagValues` applies across the **tag key** on the registry, so check whether other libraries share that key. With Observation custom conventions, prefer emitting low-cardinality values upfront and keeping granular IDs in traces/logs rather than patching afterward with `MeterFilter`.

### 7.4. Ordering `MeterFilter`s and Verifying Output

`MeterFilter`s apply sequentially in the registry; combined filters can rename, strip tags, rewrite values, or deny meters. Never register conflicting `MeterFilter` beans assuming an uncontrolled ordering. In real systems, inspect exported names/tags and write integration tests using `SimpleMeterRegistry` or exporter tests to verify **series stay within budget**.

**What `MeterFilter` does NOT do:** these filters do not scrub customers from logs/traces, reduce actual RabbitMQ queues, restrict broker-exported per-object metrics, or purge old time series already stored in Prometheus.

## 8. RabbitMQ Prometheus Plugin: Prefer Aggregated Over Full Queue Export

RabbitMQ ships the `rabbitmq_prometheus` plugin, typically listening on port `15692` once enabled. Lab admin commands:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
curl -fsS http://localhost:15692/metrics | head
```

These commands are illustrative; never expose exporter ports to the Internet. In real deployments, restrict network access/HTTP/TLS for Prometheus and secure scrape credentials per topology.

### 8.1. Comparing Three Endpoints

| Endpoint | Characteristics | When to use |
| --- | --- | --- |
| `/metrics` | **Aggregated** by default; response size stays fairly stable as queues/connections grow. | Cluster-wide monitoring, baseline alerts, and production dashboards. |
| `/metrics/per-object` | Emits metrics per queue/connection/channel and other resources; payload and serialization CPU can be huge. | Short-term debugging in small environments after weighing cost; avoid frequent broad scraping. |
| `/metrics/detailed` | Returns only the **families** and `vhost`/`queue` filters passed via query parameters. | When per-queue backlog/consumer counts are genuinely needed for a small bounded list of critical queues. |

Never set `prometheus.return_per_object_metrics = true` merely to get queue names on every chart; that option turns **even `/metrics`** into per-resource metrics and can impose heavy load. Dynamic per-tenant queues quickly overload both Prometheus and RabbitMQ.

### 8.2. Prometheus Config: Cluster Aggregate + Selected Critical Queues

Minimal `prometheus.yml` example with **two scrape jobs** hitting the same RabbitMQ exporter, scraping detailed metrics only for **two static queues** `orders.critical` and `payments.critical`:

```yaml
scrape_configs:
  - job_name: rabbitmq-aggregate
    metrics_path: /metrics
    scrape_interval: 30s
    static_configs:
      - targets: ["rabbitmq:15692"]

  - job_name: rabbitmq-critical-queues
    metrics_path: /metrics/detailed
    scrape_interval: 30s
    params:
      family: [queue_coarse_metrics, queue_consumer_count]
      vhost: ["/"]
      queue: ["^(orders[.]critical|payments[.]critical)$"]
    static_configs:
      - targets: ["rabbitmq:15692"]
```

`family`/`vhost`/`queue` are query parameters supported by `/metrics/detailed` in modern RabbitMQ versions; verify against your deployed version. A tight `queue` regex prevents exporting metrics for thousands of tenant-suffixed queues. Metrics from `/metrics/detailed` typically use the **`rabbitmq_detailed_`** prefix, so confirm actual metric names after scraping before writing PromQL/dashboards.

**Important:** `params.queue` filters by **actual queue name** regex; it does not collapse names into `orders`. If you need a `queue_class` overview, emit a bounded group metric from the app or use a controlled aggregation pipeline—never rewrite all dynamic queues into `queue=orders` during scraping without handling sample collisions on identical labelsets.

### 8.3. When Measuring a Specific Queue or Tenant Is Mandatory

Sometimes an SLA requires dedicated backlog alerts for a flagship tenant. Maintain a **small, approved, bounded list of tenants/queues**, or run a dedicated monitoring stack/tenant store with its own budget. For long-term analytics across all tenants, aggregate metrics into a warehouse/analytics database supporting per-tenant queries or periodic rollups rather than emitting per-tenant histograms in shared Prometheus.

## 9. Traces and Logs Let You Investigate Individual Customers Without Raising Metric Cardinality

Events naturally carry `operationId`, `messageId`, `correlationId`, or `customerId` for traceability. **The mistake is attaching all of them as labels on every meter.** Combine signals like this:

```mermaid
flowchart TD
    A["Alert: orders error rate > SLO"] --> B["Dashboard: service, region, tier"]
    B --> C["Sample trace: operationId / span"]
    C --> D["Access-controlled logs/audit: customerId, messageId"]
    D --> E["Fix bug or replay/idempotent reprocessing"]
```

In Micrometer Observation, **low-cardinality KeyValues** feed metrics; **high-cardinality** details belong in trace contexts/span attributes governed by sampling and retention policies. **Never assume trace attributes never leak into metric labels**: that depends on your bridge/exporter/conventions and must be verified. Never embed customer IDs in **service names, span names, or metric tags**; keep those stable.

Application logs can record `operationId`, `queueClass`, `outcome`, and `traceId` on failed messages, provided they are **sanitized and redacted**, access-controlled, and free of tokens/passwords/full PII. Configure sampling, retention, and query permissions for traces/logs because high cardinality still incurs storage costs there—it is simply **the right data shape**, not "free".

### 9.1. Do Not Abuse Message IDs as Arbitrary Label Substitutes in Exemplars

Prometheus exemplars link a histogram observation to a sampled trace ID, yet **a trace ID in an exemplar is not a time-series label**. Use exporter-supported exemplar/tracing mechanisms; never inject `traceId`/`spanId` into counter/histogram labels, which still spawns infinite series.

### 9.2. Tracing Across `RabbitTemplate` and `@RabbitListener`

When Spring AMQP Observation is enabled on producer and listener, tracing propagates context via message headers and emits send/receive spans. Align sampling and propagators across services, especially across retries, DLQs, and Shovel/Federation. You can annotate spans/logs with retry, redelivery, and queue info, but **never use redelivery count or message ID as metric labels**. When emitting one span per delivery, control sampling and do not equate span counts with exact business side effects.

## 10. Dashboards and Alerts Without One Series Per Customer

Monitoring design should start from operational questions, not from every tag you happen to have available.

| Question | Recommended metric / label | Avoid |
| --- | --- | --- |
| Which listener is failing most? | Failures/attempts by `service`, `listener_group`, `outcome`. | `messageId`, raw exception message. |
| Which customer tier sees high latency? | Histograms/timers by `tenant_tier` enum, `service`. | Raw `customerId`. |
| Is the broker congested cluster-wide? | Aggregated RabbitMQ `/metrics`: publish/deliver/ack, connections, ready/unacked. | Scraping full per-object unused. |
| Which critical queue is backing up? | `/metrics/detailed` scoped to key `queue`, `vhost`, `family`. | All reply queues / anonymous queues. |
| How many times was one message retried? | Logs/traces/audit by `operationId`, DLQ headers, bounded retry counters. | One time series per ID. |
| Does one VIP customer have a dedicated SLA? | Per-tenant table in a warehouse or a budgeted/approved subset. | Unbounded cardinality in shared Prometheus. |

### 10.1. PromQL to Measure TSDB Usage

These queries are **diagnostic hints**; verify actual metric names in your running Prometheus:

```promql
# Active series count by metric name at query time (can be expensive).
topk(20, count by (__name__) ({__name__=~"spring_rabbit.*|app_amqp_.*"}))

# Distinct queue values appearing in a selected metric.
count(count by (queue) (spring_rabbitmq_listener_seconds_count))

# Queue/tier combinations in a custom metric.
count(app_amqp_orders_delivery_attempts_total)
```

Prometheus names for Micrometer timers typically add suffixes like `_seconds_count` and `_seconds_sum`, though exact names depend on exporter and Observation settings. `count by (queue)` only works if that metric actually has a `queue` label; in newer Observation, the label may be the normalized form of `messaging.destination.name`, so check live output first. Running `count` across millions of series is itself expensive: run carefully during investigations or use scoped recording rules.

### 10.2. Alerts Protecting the Monitoring Pipeline

Watch **active series**, **series creation/churn rate**, TSDB/ingester memory, scrape duration, scrape payload size, scrape sample count, scrape failures, remote-write backlog, RabbitMQ plugin CPU, and `MeterFilter` guardrail rejections (if instrumented). A scrape rejected for exceeding `sample_limit` **does not mean the app is healthy**—it means observability just went blind.

Never treat symptoms merely by raising `sample_limit`/RAM/retention; find the newly exploding label and restore a bounded metric schema. Set budgets **per service, per registry, per exporter, per cluster, and system-wide**.

## 11. Testing Cardinality Before Production

### 11.1. Testing with 10, 100, and 1.000 Synthetic Customers

1. Use one static queue and `tier/outcome` metrics; send messages with 10, 100, and 1.000 distinct `customerId` values mapped to only a few valid tiers.
2. Verify metric label combinations **do not scale linearly with customer IDs**; with 4 tiers × 2 outcomes, the logical cap is 8 labelsets per metric per instance before infrastructure labels.
3. Send invalid/random tier headers; all unexpected values must map to `other` without creating one series per string.
4. Test a listener with `spring.gen-*` or `amq.gen-*` queues and measure what happens if automatic queue tagging is enabled; confirm policies strip or allowlist them.
5. Toggle Observation on and off to compare emitted names/tags; never assume both modes emit identical metric names.
6. Against a broker with many demo queues, compare latency/response sizes of `/metrics`, `/metrics/per-object`, and `/metrics/detailed` at safe load without stressing a live cluster.

### 11.2. Direct Unit Test with `SimpleMeterRegistry`

JUnit 5 snippet verifying bounded cardinality for the **custom metric** in Section 6; no live RabbitMQ needed since we are testing tag mapping:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class BoundedTenantTagTest {
    @Test
    void customerIdsDoNotMultiplySeries() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            for (int i = 0; i < 1_000; i++) {
                String tier = switch (i % 5) {
                    case 0 -> "free";
                    case 1 -> "standard";
                    case 2 -> "premium";
                    default -> "other";
                };
                registry.counter("app.amqp.test.attempts",
                        "tier", tier, "outcome", "success").increment();
            }

            Set<String> tiers = registry.getMeters().stream()
                    .map(meter -> meter.getId().getTag("tier"))
                    .collect(Collectors.toSet());

            assertThat(tiers).containsExactlyInAnyOrder(
                    "free", "standard", "premium", "other");
            assertThat(registry.getMeters()).hasSize(4);
        }
    }
}
```

This test verifies **bounded label design**, not RabbitMQ transport or runtime `MeterFilter` behavior. To protect the real app, add an integration test loading your real Actuator/registry config and inspect series counts exposed at `/actuator/prometheus`.

### 11.3. Alerting When Budgets Are Exceeded

When new queues or tag values exceed budget, sensible choices are: reject **registering new metrics** via guardrails and fire a dedicated alert; fold non-allowlisted values into `other`; fix instrumentation at the source; or route per-tenant analytics into a dedicated audit/warehouse pipeline. **Never silently drop metrics while assuming SLO coverage remains intact.**

## 12. Remediation Workflow When Cardinality Has Already Exploded

```mermaid
flowchart TD
    A["TSDB/scrape surge"] --> B["Isolate surging metric and label"]
    B --> C{"Metric source?"}
    C -->|"Spring AMQP / Micrometer"| D["Remove ID tags, tier allowlist, MeterFilter"]
    C -->|"RabbitMQ plugin"| E["Prefer /metrics, detailed only for critical queues"]
    D --> F["Compare before/after series counts and alert accuracy"]
    E --> F
    F --> G["Update dashboards/recording rules + manage retention"]
```

1. **Detect:** identify which service/exporter jumped in samples, series count, scrape duration, or remote-write backlog.
2. **Isolate:** inspect metric names and high-cardinality labels—especially `queue`, `routing_key`, `customerId`, `messageId`, `exception`, `listenerId`, and dynamic `instance`.
3. **Separate source:** if from Spring AMQP, fix instrumentation/Observation conventions/`MeterFilter`; if from RabbitMQ, switch scrape endpoints and restrict per-object exports.
4. **Protect services:** if monitoring itself drives excessive CPU/memory, narrow scrape scope/frequency deliberately and keep critical alerts alive first.
5. **Roll out bounded schema:** apply bounded tags, run tests, update PromQL and dashboards, and document semantic changes in runbooks.
6. **Reconcile:** old and new label schemas coexist until retention expires; do not expect stored series counts to drop instantly upon deploy. Follow monitoring team policy if TSDB compaction/deletion is needed.

## 13. Design Checklist for Multi-Tenant Spring AMQP Systems

Before adding any new label to `RabbitTemplate`, `@RabbitListener`, retry/DLQ timers, or the RabbitMQ exporter, answer:

1. **How many distinct values can this label reach?** Is it truly a static enum/queue, or dynamically built from `tenantId`/`operationId`?
2. **What is the multiplied combination count?** Include instances, regions, outcomes, exception groups, and histogram buckets.
3. **Is this label needed on every metric?** If it is only for investigating one customer, use access-controlled logs/traces/audits.
4. **Does the producer use dynamic routing keys?** `RabbitTemplate` Observation may attach routing key as a default low-cardinality key; verify real exported names/tags.
5. **Does the listener use dynamic queues?** `spring.gen-*`, `amq.gen-*`, and per-tenant queues do not belong as global metric labels.
6. **Which endpoint is the broker scraped on?** Aggregated `/metrics` or `/metrics/per-object` across all queues? Can `/metrics/detailed` scope by family and tight regex?
7. **What guardrails exist?** Tag allowlists, `MeterFilter`, series/sample quotas, and budget-breach alerts—and who owns policy updates?
8. **Is business reliability measured accurately?** Delivery attempts differ from business side effects; duplicates/redeliveries are not new orders.
9. **Is data privacy addressed?** Tenant/queue names or customer IDs may be internal/PII and should not be broadcast to everyone with Prometheus read access.

**Conclusion:** When integrating RabbitMQ with Spring AMQP, metrics remain valuable only while label **cardinality stays predictable**. Static queues, `listener_group`, `outcome`, and finite customer tiers power reliable SLOs; ephemeral queue names, dynamic routing keys, `customerId`, `messageId`, and correlation IDs cause time series to grow with data volume. Keep granular identifiers in logs/traces/audits, cap Micrometer labels **inside the application**, and choose RabbitMQ aggregated `/metrics` or filtered `/metrics/detailed` over blanket per-object scraping. That gives full visibility into publishing, consumption, retries, DLQs, and latency without turning observability itself into the bottleneck.

### References

- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): `spring.rabbitmq.listener` timer and `listenerId`, `queue`, `result`, `exception` tags.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): enabling Observation on `RabbitTemplate` and listener containers, custom conventions.
- [Spring AMQP — Generated Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): `spring.rabbit.listener`, `spring.rabbit.template` metric names and low-cardinality keys.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `ignoreTags`, `replaceTagValues`, `maximumAllowableTags`, and name-based filtering.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics`, `/metrics/per-object`, `/metrics/detailed`, metric family selection, and impact on broker/TSDB.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): choosing meaningful metric dimensions.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB time series characteristics, retention, and resource impact.
