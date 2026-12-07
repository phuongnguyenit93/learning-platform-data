# Finalize Application Testing, Resource Budget, and Metric Inventory

This capstone hands-on exercise completes the instrumentation for a Spring Boot e-commerce application. You will build a metric inventory with clear owners and semantics, implement Counter, Gauge, Timer, and DistributionSummary, connect Observation with tracing, write tests at both the registry and scrape layers, and calculate cardinality and resource budgets for the deployment environment.

The goal is to produce a set of metrics that can be operated long-term: meaningful numbers, bounded tags, backend-compatible output, tests protecting the contract, and a clear enough budget to detect when instrumentation begins causing excessive load.

The scope of the OBSERVABILITY_INSTRUMENTATION_MICROMETER module is: Using Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels. Learning Spring Boot integration, exporting metrics to monitoring systems, controlling cardinality, testing instrumentation, and interpreting operational measurements. The Synthesis Practice chapter connects those skills into an application with an accepted inventory, test suite, and resource budget.

## 1. Lab Context

The sample application is `shop-api`, a Spring Boot service that receives orders, processes checkout, calls payment providers, and places background work onto a queue. The application runs multiple replicas and is scraped by Prometheus via Spring Boot Actuator.

Main business flows:

1. API receives an order creation request.
2. Application validates and records the created order.
3. Checkout calls inventory and payment.
4. Receipt/email tasks are placed onto a queue for workers to process.
5. Application exports metrics and traces to monitor reliability, latency, throughput, and overload conditions.

Deployment assumptions for the lab:

| Component | Sample value |
| --- | --- |
| Framework | Spring Boot 3.x |
| Metrics facade | Micrometer |
| Metrics backend | Prometheus |
| Trace bridge | Brave or OpenTelemetry, choose one |
| Scrape interval | 15 seconds |
| Expected replicas | 10 |
| HTTP metrics | Actuator |
| Metric tags | Bounded value sets only |
| Queue | One logical queue in the lab: `checkout` |

Specific Spring Boot/Micrometer versions must be managed consistently via the project's dependency management. Prometheus registry packages and some export properties can differ across Micrometer lines; in implementation, use the exact artifacts and APIs of the running version.

## 2. Deliverables to Complete

After this lab, the application must satisfy the following outcomes:

- A metric inventory specifying name, type, unit, tags, semantics, owner, and consumer.
- Counters only count cumulative events; Gauges only reflect current state; Timers measure duration; DistributionSummaries measure numeric quantities.
- Observation names and low-cardinality key-values are stable.
- Trace ID, user ID, order ID, or dynamic URLs are never used as metric tags.
- Unit tests verify recording logic in the registry.
- Export tests verify name, type, unit, labels, and histogram samples.
- Integration tests verify the Actuator endpoint actually exposes the metrics.
- Budgets exist for series count, scrape payload, scrape duration, CPU, and memory.
- Sample dashboard/alert queries and an acceptance checklist are ready.

## 3. Build the Metric Inventory Before Writing Code

A metric inventory is the service's catalog of measurements. It is where everyone agrees on which operational questions each metric answers, who owns it, and what resource limits apply.

### 3.1. Proposed Metric Catalog

| Metric name in Micrometer | Type | Unit | Bounded tags | Operational question |
| --- | --- | --- | --- | --- |
| `shop.orders.created` | Counter | orders | `channel`: web/mobile | Order creation rate by channel? |
| `shop.checkout.duration` | Timer + histogram | seconds on Prometheus export | `operation`: checkout; `outcome`: success/error | How slow or error-prone is checkout? |
| `shop.queue.depth` | Gauge | tasks | `queue`: checkout | Is the checkout queue backing up? |
| `shop.payload.size` | DistributionSummary + histogram | bytes | `route`: create | Are order creation payloads growing abnormally? |
| `shop.worker.active` | Gauge | workers | `pool`: checkout/notification | How many workers are busy? |
| `shop.worker.completed` | FunctionCounter | tasks | `pool`: checkout/notification | How many tasks completed during the process lifetime? |
| `shop.payment.calls` | Counter | calls | `provider`: provider-a/provider-b; `outcome`: success/error | Which provider is failing or called most often? |

Do not add a tag to the inventory unless there is a specific operational question that tag needs to answer. Every tag multiplies the number of series combinations. If you need to investigate a single individual request, use trace/log correlation.

### 3.2. Specify the Contract for Each Metric

Each inventory row should include additional governance fields:

| Field | Content |
| --- | --- |
| Owner | Team responsible for instrumentation and queries. |
| Update point | Business location that modifies the meter. |
| Reset behavior | Counters reset on process restart; Gauges reflect current state. |
| Label cardinality | Maximum number of values per tag. |
| Histogram config | Exported bucket/SLO boundaries. |
| Dashboard | Panels using the metric. |
| Alert | Rules depending on the metric and no-data conditions. |
| Deprecation | Rules for changing name/tag/unit during upgrades. |

Metrics without an owner or consumer are hard to maintain. Before adding a new metric, identify who will use it and who is responsible when semantics change.

## 4. Set Up Dependencies and Metrics Endpoints

With Maven, the application needs Actuator and the Prometheus registry. Specific versions are managed via the Spring Boot BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Expose the needed endpoints in the lab environment:

```yaml
spring:
  application:
    name: shop-api

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: shop-api
```

In production, expose only endpoints compliant with network and security policies. Metrics endpoints should typically be restricted to the monitoring network or management interface.

## 5. Build the Instrumentation Component

Register meters once in the constructor/bean and reuse them. Do not create meters per request or use dynamic IDs as tags.

The example below illustrates a component centrally managing core measurements. Enums enforce bounded tag values right in the instrumentation API:

```java
public enum OrderChannel {
    WEB("web"),
    MOBILE("mobile");

    private final String tagValue;

    OrderChannel(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
```

Metrics component:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.concurrent.BlockingQueue;
import java.util.function.Supplier;

public final class ShopMetrics {
    private final MeterRegistry registry;
    private final Counter webOrdersCreated;
    private final Counter mobileOrdersCreated;
    private final Timer checkoutSuccess;
    private final Timer checkoutError;
    private final DistributionSummary createPayloadBytes;
    private final BlockingQueue<?> checkoutQueue;

    public ShopMetrics(
            MeterRegistry registry,
            BlockingQueue<?> checkoutQueue) {
        this.registry = registry;
        this.checkoutQueue = checkoutQueue;

        this.webOrdersCreated = Counter.builder("shop.orders.created")
                .tag("channel", "web")
                .description("Orders created through web channel")
                .register(registry);

        this.mobileOrdersCreated = Counter.builder("shop.orders.created")
                .tag("channel", "mobile")
                .description("Orders created through mobile channel")
                .register(registry);

        this.checkoutSuccess = Timer.builder("shop.checkout.duration")
                .tag("operation", "checkout")
                .tag("outcome", "success")
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(1))
                .register(registry);

        this.checkoutError = Timer.builder("shop.checkout.duration")
                .tag("operation", "checkout")
                .tag("outcome", "error")
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(1))
                .register(registry);

        this.createPayloadBytes =
                DistributionSummary.builder("shop.payload.size")
                        .baseUnit("bytes")
                        .tag("route", "create")
                        .serviceLevelObjectives(1024, 4096, 8192, 65536)
                        .register(registry);

        Gauge.builder(
                        "shop.queue.depth",
                        checkoutQueue,
                        queue -> queue.size())
                .tag("queue", "checkout")
                .description("Tasks waiting in checkout queue")
                .register(registry);
    }

    public void orderCreated(OrderChannel channel) {
        switch (channel) {
            case WEB -> webOrdersCreated.increment();
            case MOBILE -> mobileOrdersCreated.increment();
        }
    }

    public <T> T measureCheckout(Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException | Error error) {
            outcome = "error";
            throw error;
        } finally {
            sample.stop("success".equals(outcome)
                    ? checkoutSuccess
                    : checkoutError);
        }
    }

    public void recordCreatePayloadBytes(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be non-negative");
        }
        createPayloadBytes.record(bytes);
    }
}
```

Key points to note:

- Two Counters share the same name with two fixed tag values.
- The Timer uses two fixed outcomes; do not use exception messages as tags.
- The Gauge reads the real queue. The component keeps a strong reference to the queue and the callback only reads `size()`.
- DistributionSummary records bytes, not duration.
- `Timer.Sample` measures from start until the action finishes and records into the corresponding timer.
- If you need to distinguish validate/reserve/authorize, create meters from a fixed-value operation enum rather than accepting free-form strings.
- The example uses Java 17 switch expressions; for older Java versions, replace with the corresponding switch statement.

`Timer.start(registry)` creates a sample using the registry's clock. When stopped, the sample records duration into the target Timer; this preserves the Timer's unit conversion and avoids computing durations via manual subtraction.

## 6. Extend Worker and Payment Metrics

For a `ThreadPoolExecutor`, you can observe active workers and completed task counts directly from the executor. Keep a strong reference to the executor in the bean that owns the pool:

```java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ThreadPoolExecutor;

public final class WorkerPoolMetrics {
    private final ThreadPoolExecutor executor;

    public WorkerPoolMetrics(
            MeterRegistry registry,
            ThreadPoolExecutor executor,
            String poolName) {
        this.executor = executor;

        Gauge.builder(
                        "shop.worker.active",
                        executor,
                        ThreadPoolExecutor::getActiveCount)
                .tag("pool", poolName)
                .register(registry);

        FunctionCounter.builder(
                        "shop.worker.completed",
                        executor,
                        ThreadPoolExecutor::getCompletedTaskCount)
                .tag("pool", poolName)
                .register(registry);
    }
}
```

`FunctionCounter` reads a cumulative value managed by the executor; it does not increment the count itself. If you need to separate `success`/`error` outcomes, instrument the task wrapper and increment two Counters with a bounded `outcome` tag at the corresponding completion point.

Only pass `poolName` from a fixed set of configured names like `checkout` or `notification`. Do not take pool names from requests or user data.

Payment metrics should constrain `provider` and `outcome` using enums or pre-registered meters. Never pass free-form provider names from requests into tags.

Example pre-registering the four valid provider/outcome combinations:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class PaymentMetrics {
    private final Counter providerASuccess;
    private final Counter providerAError;
    private final Counter providerBSuccess;
    private final Counter providerBError;

    public PaymentMetrics(MeterRegistry registry) {
        this.providerASuccess = counter(registry, "provider-a", "success");
        this.providerAError = counter(registry, "provider-a", "error");
        this.providerBSuccess = counter(registry, "provider-b", "success");
        this.providerBError = counter(registry, "provider-b", "error");
    }

    private Counter counter(
            MeterRegistry registry, String provider, String outcome) {
        return Counter.builder("shop.payment.calls")
                .tag("provider", provider)
                .tag("outcome", outcome)
                .register(registry);
    }

    public void record(PaymentProvider provider, boolean success) {
        switch (provider) {
            case PROVIDER_A -> {
                if (success) providerASuccess.increment();
                else providerAError.increment();
            }
            case PROVIDER_B -> {
                if (success) providerBSuccess.increment();
                else providerBError.increment();
            }
        }
    }
}
```

The `PaymentProvider` enum in the example must contain only `PROVIDER_A` and `PROVIDER_B` matching the tag normalization above. If adding a new provider, update the inventory, series budget, and tests in the same change.

## 7. Wrap Business Operations with Observation

Observation allows a single operation to be handled by multiple handlers, such as metrics and tracing. Use stable names and low-cardinality key-values:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderService {
    private final ObservationRegistry observations;
    private final CheckoutProcessor checkoutProcessor;

    public OrderService(
            ObservationRegistry observations,
            CheckoutProcessor checkoutProcessor) {
        this.observations = observations;
        this.checkoutProcessor = checkoutProcessor;
    }

    public CheckoutResult checkout(Order order, OrderChannel channel) {
        return Observation.createNotStarted(
                        "shop.order.checkout", observations)
                .contextualName("checkout-order")
                .lowCardinalityKeyValue("channel", channel.tagValue())
                .observe(() -> checkoutProcessor.process(order));
    }
}
```

Do not simultaneously record two Timers for the same time span without a clear purpose. If an Observation handler already creates metrics for the checkout operation, manual metrics should measure a different boundary or add dimensions not supplied by the shared convention.

Trace ID, span ID, and order ID are not low-cardinality key-values. If you need these IDs for investigation, use high-cardinality trace attributes according to tracing policy or log correlation; do not turn them into metric labels.

## 8. Integrate Metrics into the Processing Flow

Place metric recording statements where the event actually occurs:

| Point in flow | Metric | When updated |
| --- | --- | --- |
| Order successfully created | `shop.orders.created` | After business logic confirms order creation succeeded. |
| Checkout completes | `shop.checkout.duration` | Wraps the entire defined checkout boundary. |
| Task placed in queue | `shop.queue.depth` | Gauge reads the queue automatically; do not manually increment in parallel if the queue is already the source of truth. |
| Payload received | `shop.payload.size` | Record byte count after determining exact payload size. |
| Worker executes task | `shop.worker.active` | Gauge reads pool/executor state. |
| Worker completes | `shop.worker.completed` | FunctionCounter reads completed task count, or Counter increments once after each task. |
| Payment provider returns result | `shop.payment.calls` | Counter increments by bounded `provider` and `outcome`. |

Do not place `orderCreated()` before transaction commit if the metric means "durably created order". If you only want to count incoming requests, use another metric such as `shop.orders.requests` and document its distinct semantics.

## 9. Design Tags with Bounded Cardinality

Normalize input data before calling meters:

```java
public enum PaymentProvider {
    PROVIDER_A("provider-a"),
    PROVIDER_B("provider-b");

    private final String tagValue;

    PaymentProvider(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
```

Do not write:

```java
Counter.builder("shop.payment.calls")
        .tag("provider", request.providerName())
        .tag("order_id", order.id())
        .tag("trace_id", currentTraceId)
        .register(registry)
        .increment();
```

The code above can create new series for each provider string, order ID, or trace ID. Convert `provider` to an enum/allowlist and keep trace/order IDs in logs or traces.

For HTTP routes, use URI templates such as `/orders/{id}` instead of `/orders/938271`. For `outcome`, use agreed values like `success`, `error`, `rejected`. Do not use exception messages or response bodies as tags.

## 10. Calculate Series Budget Before Enabling Histograms

Cardinality is the number of label combinations that can appear. For non-histogram metrics, the series count is roughly the product of the cardinalities of each tag. For classic Prometheus histograms, each label combination creates multiple sample series: the buckets, `_sum`, and `_count`.

Budgeting formulas:

```text
Series per metric family
  = product(cardinality of each tag)

Histogram series per family
  ≈ label combinations × (emitted bucket count + 2)
```

In the histogram formula, `emitted bucket count` includes the `+Inf` bucket; the two extra series are `_sum` and `_count`. Depending on the registry/version, a Timer or DistributionSummary may also emit auxiliary samples such as `_max` or `_created`. The table below estimates core bucket/sum/count series; count all samples in actual scrape output to finalize the budget.

### 10.1. Estimate for the Sample Catalog

Assuming the histogram configuration exports the bucket counts shown in the table below:

| Metric | Label combinations | Bucket count incl. +Inf | Estimated series |
| --- | ---: | ---: | ---: |
| `shop.orders.created` | 2 channel | — | 2 |
| `shop.checkout.duration` | 1 operation × 2 outcome = 2 | 6 (5 SLO boundaries + +Inf) | 2 × (6 + 2) = 16 |
| `shop.queue.depth` | 1 queue | — | 1 |
| `shop.payload.size` | 1 route | 5 (4 SLO boundaries + +Inf) | 1 × (5 + 2) = 7 |
| `shop.worker.active` | 2 pool | — | 2 |
| `shop.worker.completed` | 2 pool | — | 2 |
| `shop.payment.calls` | 2 provider × 2 outcome = 4 | — | 4 |
| **Total** | | | **34** |

This is a small example to illustrate the calculation. If you add `operation`, `outcome`, `region`, or `pool` tags, recalculate. If automatic percentile histograms are enabled, the bucket count depends on the registry and configuration; do not assume only the declared SLO boundaries are emitted.

For applications with many routes, instances, and built-in metrics, the actual series count will be larger. Capture scrape output in staging to count series rather than using the estimate above as the final production figure.

### 10.2. Multiply by Replicas and Headroom

If estimating 34 custom series per replica and deploying 10 replicas:

```text
34 series/replica × 10 replicas = 340 custom series
```

Reserve headroom for controlled changes, for example 25%:

```text
340 × 1.25 = 425 custom series budget
```

Headroom is not an excuse to add arbitrary tags. It is a buffer for reviewed changes.

## 11. Set a Sample Resource Budget

Budgets require verifiable measurements and alert thresholds. The table below is a reference target for the lab with 10 replicas; adjust for your actual backend, scrape interval, traffic, and infrastructure limits.

| Item | Sample lab budget | How to measure |
| --- | ---: | --- |
| Custom series | ≤ 50/replica | Count series from scrape output per metric inventory. |
| Built-in series | ≤ 250/replica | Count JVM, process, HTTP, and executor metrics. |
| Total series | ≤ 300/replica | Sum the entire exposition of one replica. |
| Total series for 10 replicas | ≤ 3,000 | Multiply series/replica by replica count. |
| Scrape interval | 15 seconds | Prometheus target configuration. |
| Scrape response size | ≤ 256 KiB/replica | Measure exposition body size. |
| Scrape duration p95 | ≤ 100 ms | Track scrape duration or measure via integration/load tests. |
| Instrumentation CPU overhead | Target ≤ 1% service CPU at standard load | Compare identical workloads with instrumentation on/off. |
| Instrumentation memory overhead | Target ≤ 32 MiB/replica | Compare heap/RSS and meter count under identical workloads. |

CPU/memory values are lab targets, not universal guarantees of Micrometer. Record baselines and actual measurements. If budgets are missed, reduce meters/tags/buckets or tune scrape/export before increasing service resources.

### 11.1. Estimate Ingestion Rate

With 3,000 total series scraped every 15 seconds, the average sample rate is roughly:

```text
3,000 / 15 = 200 samples/second
```

This estimate excludes failed scrapes, jitter, recording rules, or other targets. It helps visualize ingest cost without replacing actual metrics from Prometheus.

If each replica returns up to 256 KiB and there are 10 replicas, maximum exposition per scrape cycle is around 2.5 MiB. At once every 15 seconds, average bandwidth is roughly 171 KiB/s before HTTP overhead. Unusually large payloads often signal growing tag cardinality or histogram bucket counts.

## 12. Build Multi-Layered Tests

A test reading `counter.count()` only checks the meter in memory. A complete test suite must verify logic, export format, HTTP endpoints, cardinality, and resources.

| Layer | Tools | What to prove |
| --- | --- | --- |
| Unit | `SimpleMeterRegistry` | Counter, Timer, Gauge, and Summary receive the right events. |
| Concurrency | `ExecutorService`, `CountDownLatch` | Concurrent writes lose no updates and Gauges return to the right state. |
| Registry export | Prometheus registry `scrape()` | Name, type, unit, tags, and histograms serialize correctly. |
| HTTP integration | `@SpringBootTest`, `MockMvc`/`WebTestClient` | Actuator endpoint exposes the expected content. |
| Cardinality | Registry meter IDs and scrape output | Tag values stay within allowlist, series do not exceed budget. |
| Resource/load | Load tests and scrape measurements | CPU, memory, scrape duration, and payload stay within budget. |

## 13. Unit Tests for Meter Logic

Example verifying Counter, Timer, Summary, and Gauge with `SimpleMeterRegistry`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.LinkedBlockingQueue;
import org.junit.jupiter.api.Test;

class ShopMetricsTest {
    @Test
    void recordsOrdersCheckoutPayloadAndQueueDepth() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            var queue = new LinkedBlockingQueue<String>();
            ShopMetrics metrics = new ShopMetrics(registry, queue);

            metrics.orderCreated(OrderChannel.WEB);
            metrics.recordCreatePayloadBytes(4096);
            metrics.measureCheckout(() -> "accepted");
            queue.add("task-1");

            assertThat(registry.get("shop.orders.created")
                    .tag("channel", "web")
                    .counter().count()).isEqualTo(1.0);

            assertThat(registry.get("shop.checkout.duration")
                    .tag("operation", "checkout")
                    .tag("outcome", "success")
                    .timer().count()).isEqualTo(1);

            assertThat(registry.get("shop.payload.size")
                    .summary().count()).isEqualTo(1);

            assertThat(registry.get("shop.queue.depth")
                    .tag("queue", "checkout")
                    .gauge().value()).isEqualTo(1.0);
        }
    }
}
```

This test verifies the recording path in the registry. It does not check Prometheus names, exported units, HTTP endpoints, or backend scraping.

Add a test for the exception path to verify the Timer `error` outcome increments once and the exception is still rethrown. Do not catch exceptions and silently turn failed operations into successes just to make tests pass.

## 14. Test Concurrency and Gauge State

If multiple workers modify a queue or active task count concurrently, use thread-safe state sources such as `BlockingQueue`, `AtomicInteger`, or executor state provided by thread-safe APIs.

The lab needs to verify:

- Counter count equals actual events after all tasks finish.
- Timer count equals the number of measured tasks.
- Queue depth Gauge reflects the current queue.
- Active worker Gauge returns to 0 after tasks finish.
- No tasks are left behind when the test ends.
- Executor is shut down in `finally`.

Use `CountDownLatch` or `Future.get()` to wait for tasks to finish. Do not assert a Gauge value while workers are still mutating it if the test expects an exact snapshot at a point in time.

Example small stress test for Counter and Gauge source:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrentMeterTest {
    @Test
    void recordsConcurrentUpdatesAndRestoresActiveState() throws Exception {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter completed = registry.counter("test.tasks.completed");
            AtomicInteger active = new AtomicInteger();
            Gauge.builder("test.tasks.active", active, AtomicInteger::get)
                    .register(registry);

            int workers = 8;
            int incrementsPerWorker = 10_000;
            CountDownLatch ready = new CountDownLatch(workers);
            CountDownLatch start = new CountDownLatch(1);
            CountDownLatch done = new CountDownLatch(workers);
            ExecutorService pool = Executors.newFixedThreadPool(workers);

            try {
                for (int i = 0; i < workers; i++) {
                    pool.execute(() -> {
                        ready.countDown();
                        try {
                            start.await();
                            for (int j = 0; j < incrementsPerWorker; j++) {
                                active.incrementAndGet();
                                try {
                                    completed.increment();
                                } finally {
                                    active.decrementAndGet();
                                }
                            }
                        } catch (InterruptedException error) {
                            Thread.currentThread().interrupt();
                        } finally {
                            done.countDown();
                        }
                    });
                }

                assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
                start.countDown();
                assertThat(done.await(10, TimeUnit.SECONDS)).isTrue();
                assertThat(completed.count()).isEqualTo(80_000.0);
                assertThat(registry.get("test.tasks.active")
                        .gauge().value()).isEqualTo(0.0);
            } finally {
                pool.shutdownNow();
                pool.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }
}
```

This test exercises shared meter writes across workers and an `AtomicInteger` state source. In real tests, ensure all workers complete before asserting; if a timeout occurs, fail the test instead of continuing to inspect an unstable snapshot.

## 15. Export Test with the Prometheus Registry

Use the backend-matching registry to verify exposition. With modern Micrometer Prometheus, the package is usually `io.micrometer.prometheusmetrics`; some older versions use a different package.

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

class ShopPrometheusExportTest {
    @Test
    void exportsCounterNameTypeAndLabels() {
        try (PrometheusMeterRegistry registry =
                     new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
            Counter.builder("shop.orders.created")
                    .tag("channel", "web")
                    .register(registry)
                    .increment(2.0);

            String exposition = registry.scrape();

            assertThat(exposition)
                    .contains("# TYPE shop_orders_created_total counter")
                    .contains("channel=\"web\"");
        }
    }
}
```

Do not snapshot the entire exposition if sample order or HELP text is not part of the contract. Assert the key parts: normalized name, type, tags, and sample values.

For Timer histograms, check `_count`, `_sum`, buckets needed for SLOs, and the `seconds` unit. For DistributionSummary, verify the unit is `bytes` per the chosen convention.

The SLO buckets in the example are chosen to check operational thresholds with a predictable budget. p95 from a small number of buckets will be a coarse estimate; if dashboards need more accurate percentiles, enable percentile histograms, count the actual buckets from exposition, and update the series budget.

## 16. Integration Test for the Actuator Endpoint

An integration test must prove metrics are registered into the registry that Spring Boot exports:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,metrics,prometheus"
})
@AutoConfigureMockMvc
class MetricsEndpointTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    MeterRegistry registry;

    @Test
    void exposesApplicationMetric() throws Exception {
        registry.counter("test.shop.visible").increment();

        mockMvc.perform(get("/actuator/prometheus"))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        containsString("test_shop_visible_total")));
    }
}
```

Static imports and Spring test dependencies must be added according to your stack. If the application has security enabled, configure authentication/authorization in the test. If the management server uses a separate port or base path, verify the actual deployed endpoint.

HTTP 200 is not enough; the body must contain the expected metric. Conversely, metrics in `SimpleMeterRegistry` do not prove the production Prometheus registry receives the data.

## 17. Test Cardinality and Tag Policy

Test that inputs are normalized before becoming tags. For instance, a provider not in the enum/allowlist must be mapped to `other` or rejected at the validation layer; do not register a new meter for every free-form string.

The test suite should generate many requests with different order IDs while verifying:

- No `order_id` tag exists.
- No `trace_id` or `span_id` exists in meter IDs.
- Routes are normalized to URI templates.
- `provider`/`outcome` only contain defined values.
- Total meters/series do not exceed the sample budget.
- A `MeterFilter` limiting cardinality does not silently drop critical metrics.

If using `maximumAllowableTags`, test both within-limit and over-limit cases. Document clearly which meters are denied and have appropriate operational alerts.

## 18. Minimal Dashboards and Alerts

A metric inventory is only useful when queries answer operational questions.

### 18.1. Order Creation Rate

```promql
sum by (channel) (
  rate(shop_orders_created_total[5m])
)
```

### 18.2. P95 Checkout Latency

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(shop_checkout_duration_seconds_bucket[5m])
  )
)
```

### 18.3. Queue Backlog

```promql
max by (queue) (shop_queue_depth)
```

### 18.4. Payment Error Ratio

```promql
sum(rate(shop_payment_calls_total{outcome="error"}[5m]))
/
sum(rate(shop_payment_calls_total[5m]))
```

This query measures the error ratio of payment calls across registered providers. In production, define no-traffic/no-data behavior for ratios and create a separate alert if a service cannot be scraped. Do not force the denominator to a constant in division just to mask a lack of data.

Dashboards should display proper units, legend by useful tags, and avoid creating a panel per dynamic ID. Alerts should include a `for` duration, severity, runbook, and stable label grouping.

## 19. Measure Budgets in Staging

Run the same workload under two configurations: full instrumentation enabled and a minimal baseline configuration. Keep request counts, payloads, concurrency, JVM flags, and run duration identical for a fair comparison.

Collect:

- CPU usage and process CPU time.
- Heap/RSS and GC activity.
- Meter/series count per registry.
- `/actuator/prometheus` response body size.
- Scrape duration.
- Request latency p50/p95/p99.
- Exporter/Collector queue or send errors if using push.
- Actual tag value counts per inventory.

Compare the delta between both runs. If instrumentation increases CPU or memory beyond budget, check meter counts, histograms, tag cardinality, and Gauge callbacks before increasing service resources.

Do not benchmark just once. Run long enough to warm up the JVM and observe steady state. Use identical loads and repeat to reduce noise.

## 20. Troubleshooting When Exceeding Budget

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Series grow rapidly after deploy | Dynamic tags or unnormalized routes | Use enums/allowlists and URI templates. |
| Scrape body too large | Histogram has too many buckets or too many tag combinations | Reduce tags, limit buckets, and enable histograms only for metrics needing quantiles. |
| Scrape duration increases | Too many meters or slow Gauge callbacks | Count series, make callbacks read only in-memory state. |
| CPU increases | Recording too many meters, many tag combinations, or duplicate instrumentation | Measure overhead, remove duplicate measurements, and reduce cardinality. |
| Heap increases | Too many meter identities and tag objects | Identify meter names/tags creating new series; do not create meters per request. |
| Dashboard p95 is wrong | Unit or bucket config changed | Check exposition and SLO boundaries. |
| Queue Gauge negative or mismatched | Source state updated incorrectly or double-measured | Use queue/executor as source of truth; check enqueue/dequeue paths. |
| Ratio alert shows NaN/no data | Zero denominator or missing series | Define no-traffic behavior and add a separate `absent` alert. |

## 21. Hand Over the Metric Inventory

Conclude the lab with an inventory file maintained by the team. Each metric must include:

- Micrometer name and expected exported name.
- Type, unit, and semantics.
- Tag keys along with maximum value sets.
- Histogram/SLO configuration if applicable.
- Owner and service.
- Code update point.
- Dashboard panel, PromQL query, and alert rule.
- Series budget per replica and cluster-wide.
- Date added, modified, or deprecated.

When changing a metric name, type, unit, tag, or semantics, update the inventory and test exposition before deploying. If it is a breaking change, dual-publish during a transition period, migrate dashboards/alerts, and only then retire the old metric.

## 22. Acceptance Criteria

The lab is considered complete when all the following conditions are met:

- [ ] Metric inventory covers order, checkout, queue, worker, and payment flows.
- [ ] Each metric has an owner, type, unit, semantics, and update point.
- [ ] Tag values are bounded by enums/allowlists or normalization.
- [ ] No trace ID, span ID, user ID, or order ID appears in metric labels.
- [ ] Counter, Gauge, Timer, and DistributionSummary are used with proper semantics.
- [ ] Gauge sources live long enough and are thread-safe to read concurrently.
- [ ] Observations have stable names and low-cardinality key-values.
- [ ] Unit tests check meter values and both success/error paths.
- [ ] Concurrency tests verify updates and post-completion state.
- [ ] Prometheus scrape tests verify name/type/unit/labels/histograms.
- [ ] Actuator integration tests verify the endpoint and response body.
- [ ] Cardinality estimates account for replica multiplier and histogram series.
- [ ] Scrape payload/duration, CPU, and memory are measured against the budget.
- [ ] Dashboard queries and alert rules have tests or verification steps.
- [ ] Ownership, deprecation policy, and metric migration process are defined.

## 23. Deliverables to Hand Off

Upon completion, the development team should have four outputs:

1. **Metric inventory:** catalog of measurements with contracts and owners.
2. **Instrumentation code:** measurement components, Observation conventions, and registry configuration.
3. **Test suite:** unit, concurrency, exposition, Actuator, and cardinality/resource checks.
4. **Operations note:** series/resource budgets, dashboard queries, alerts, runbooks, and metric upgrade policies.

This capstone hands-on exercise connects instrumentation with operational quality. A metric is only useful when it has clear semantics, bounded tags, contract-compliant output, and a measured resource budget. Finalize the inventory first, test from registry through scrape/export, and verify cardinality, CPU, memory, and dashboards/alerts under realistic load. When those conditions are documented and owned, the Micrometer measurement suite can continue evolving while keeping costs controlled and maintaining trust in operational numbers.
