# Adding Counters, Gauges, and Timers for Clearly Scoped Business Needs

A Spring Boot application already exposes JVM, HTTP, and connection-pool metrics at <code>/actuator/prometheus</code>. Yet when operators ask "how many orders are genuinely created per minute?", "how many order-fulfillment jobs are currently running?", or "how long does payment authorization take?", infrastructure dashboards cannot answer. Infrastructure metrics show **how the application is running**, but they do not automatically capture **well-bounded business events**.

In the **Java and Spring Boot** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson walks through adding three **Micrometer** meter types—Counter, Gauge, and Timer—at the right places in business workflows; configuring Spring Boot Actuator for Prometheus scraping; designing bounded labels; and turning the data into PromQL, recording/alerting rules, and Grafana. The goal is not "as many metrics as possible," but **a small, semantically sound, verifiable measurement contract that operates stably in TSDB**.

Examples illustrate common **Spring Boot 3.x/4.x with Micrometer** APIs using Spring Boot's dependency management rather than pinning arbitrary Micrometer versions. Exported Prometheus metric names can be affected by registry, naming convention, and version; always **inspect live <code>/actuator/prometheus</code> output** to confirm names before placing them in rules. Java snippets are presented for learning and integration into an appropriate project; building/running the app, automated testing, and QA are executed separately.

## 1. Learning Objectives

Upon completion, you will be able to:

- Distinguish **events that occurred and are counted**, **state existing at scrape time**, and **duration to complete an operation**.
- Choose Counter, Gauge, or Timer based on the tracking goal, avoiding adding a separate Counter when a Timer already provides <code>count</code> for the same event.
- Inject Spring Boot's <code>MeterRegistry</code>, register meters **once** with bounded labels, and update them at the exact business boundary.
- Avoid Gauges disappearing due to garbage collection, miscounting by incrementing Counters before transaction commit, and Timers missing exception paths.
- Enable and secure <code>/actuator/prometheus</code>, set up scrape jobs, and check <code>up</code> alongside live samples.
- Use <code>rate()</code>, <code>increase()</code>, and <code>histogram_quantile()</code> to measure throughput, trends, and latency with proper semantics.
- Enforce cardinality limits, write runbooks, evaluate operational value, and test meter contracts via a lab.

## 2. Start from Business Questions, Not from APIs

Before writing Java code, articulate a concrete question an on-call engineer or product owner truly needs answered. Example for a <code>checkout</code> service:

| Question | Event/State to Measure | Metric Type | Recording Point |
|---|---|---|---|
| How many orders were successfully created in 5 minutes? | **Committed orders** reaching accepted business state | Counter | After confirming commit succeeded |
| How many fulfillment tasks are executing right now? | **Active running tasks** in this process | Gauge | Increment on start; decrement in <code>finally</code> |
| How long does payment authorization take? | **Duration** from starting the call until result or error | Timer | Start before the operation; stop on every exit path |
| What is the payment decline ratio? | Authorizations with outcome <code>declined</code> / all authorizations | **Timer count**, split by outcome | No duplicate Counter alongside Timer |
| What is the 5-minute p95 payment authorization latency? | Execution time distribution | Timer **with histogram** | Computed from buckets after scrape |

Three decisions must be settled **before coding**:

1. **Start/end boundary**: does "order created" mean button click, HTTP 202 returned, DB commit, or event published? Those milestones are not equivalent.
2. **What one measurement means**: one request, one attempt, one unique order, or a retried event? If retries re-trigger logic, a counter might measure *attempts* rather than *unique orders*.
3. **Observation scope**: per JVM, per pod, per service, or cluster-wide? An in-process Counter/Gauge is not a company-wide source of truth.

For example, this lesson adopts a deliberate contract:

~~~text
checkout.orders.created
  = number of successful order-commit events observed by this service
  = Counter; excludes failed requests and pre-commit steps

checkout.fulfillment.active
  = number of fulfillment tasks running inside this current process
  = Gauge; not durable queue depth in a database

checkout.payment.authorization
  = duration of a payment authorization call until completion
  = Timer; outcome label in {approved, declined, error}
~~~

## 3. How Do Counter, Gauge, and Timer Differ?

| Aspect | Counter | Gauge | Timer |
|---|---|---|---|
| What does it measure? | Cumulative event counts/amounts | **Current** value at read time | Completion count and total duration of operations |
| Value direction | Monotonically increasing within process lifetime; resets on restart | Can increase and decrease | Cumulative count and sum; histogram if enabled |
| Typical Java API | <code>counter.increment()</code> | <code>Gauge.builder(..., state, getter)</code> | <code>Timer.Sample.start/stop</code>, <code>timer.record(...)</code> |
| Typical PromQL | <code>rate(counter_total[5m])</code> | Read directly; optionally <code>sum</code> by service | <code>rate(timer_seconds_sum[5m]) / rate(timer_seconds_count[5m])</code> |
| Common mistakes | Counting before commit succeeds; forgetting retries | Using Gauge for cumulative requests; losing state to GC | Measuring still-running tasks; confusing client percentiles with aggregatable histograms |

**Counter** fits events that happened and accumulate over time. Raw Counter graphs are unsuited for comparing instances with different uptimes; use <code>rate</code> or <code>increase</code> for rates and windowed deltas.

**Gauge** is a state snapshot. If 20 tasks start and finish between two scrapes, the Gauge only shows the value at the moment Prometheus polls—it **cannot reconstruct fluctuations between scrapes**.

**Timer** measures completed operation durations, providing at least count and total time. If you only need "how many payment authorization calls occurred," use the Timer's <code>_seconds_count</code> series; adding a separate Counter for the exact same calls introduces redundant data and drift risk.

### What About Tasks Running for Hours?

Standard Timers record a sample **when work finishes**. If you need visibility into durations of **in-flight** tasks, consider <code>LongTaskTimer</code> or an in-flight Gauge depending on the question. Do not expect a completion-based Timer to tell you "a job has been stuck running for over 2 hours."

## 4. Preparing Spring Boot Actuator and the Prometheus Registry

A Spring Boot app requires:

- <code>spring-boot-starter-actuator</code>: provides endpoint infrastructure and metrics auto-configuration.
- <code>micrometer-registry-prometheus</code>: registry exporting metrics in Prometheus format.
- An HTTP starter (such as Spring Web) if the lab exposes APIs; not strictly required just to register meters in a non-HTTP app.

Maven example **inside a project already using the Spring Boot parent or BOM**:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Gradle example when the Spring Boot plugin and dependency management are configured:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Never declare both Maven and Gradle in the same project; use your application's build tool. Rely on a compatible BOM instead of manually pairing untested versions of <code>micrometer-core</code>, registry, and Spring Boot.

In <code>application.yml</code>:

~~~yaml
spring:
  application:
    name: checkout

management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  metrics:
    tags:
      service: checkout
~~~

Once Actuator is enabled and accessible, Prometheus exposition is typically at:

~~~text
GET http://localhost:8080/actuator/prometheus
~~~

Path and port can differ if <code>management.server.port</code>, <code>management.endpoints.web.base-path</code>, or a reverse proxy is configured. **Never publish all Actuator endpoints by default** via <code>include: "*"</code> in real environments; many endpoints expose sensitive internal details. If Spring Security or custom filter chains are active, verify Prometheus scrape authorization.

### Why Use an Injected <code>MeterRegistry</code>?

Spring Boot auto-configures the registry along with JVM, HTTP, and process/system meters based on the classpath. When adding custom metrics, inject the Spring-managed <code>MeterRegistry</code>:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class MetricsExample {
    private final MeterRegistry registry;

    public MetricsExample(MeterRegistry registry) {
        this.registry = registry;
    }
}
~~~

Never instantiate a fresh registry per request; those meters will **not belong to the registry** exported by Actuator, causing the classic "counter incremented yet missing from <code>/actuator/prometheus</code>" issue.

## 5. Unified Example: One Component Managing Three Signals

The example below defines three measurements for **distinct events**, intentionally avoiding double counting: a Counter for order commits, a Gauge for active fulfillment, and a Timer for payment authorization duration. Outcome tags use a closed enum rather than raw user input. The code assumes **Java 17+** and the Micrometer/Spring Boot dependencies above.

~~~java
package example.checkout.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

@Component
public final class CheckoutBusinessMeters {
    public enum PaymentOutcome {
        APPROVED, DECLINED, ERROR
    }

    private final MeterRegistry registry;
    private final Counter ordersCreated;
    private final AtomicInteger activeFulfillments = new AtomicInteger();
    private final Map<PaymentOutcome, Timer> paymentTimers =
            new EnumMap<>(PaymentOutcome.class);

    public CheckoutBusinessMeters(MeterRegistry registry) {
        this.registry = registry;

        ordersCreated = Counter.builder("checkout.orders.created")
                .description("Committed orders observed by this service instance.")
                .register(registry);

        // Micrometer tracks the object with a weak reference:
        // hold AtomicInteger in a field so it is not garbage collected.
        Gauge.builder("checkout.fulfillment.active",
                        activeFulfillments, AtomicInteger::get)
                .description("Fulfillment operations in progress on this instance.")
                .register(registry);

        // Only 3 fixed outcomes exist, keeping label combinations bounded.
        for (PaymentOutcome outcome : PaymentOutcome.values()) {
            Timer timer = Timer.builder("checkout.payment.authorization")
                    .description("Time spent on a payment authorization attempt.")
                    .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
                    .publishPercentileHistogram()
                    .minimumExpectedValue(Duration.ofMillis(1))
                    .maximumExpectedValue(Duration.ofSeconds(5))
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofMillis(300),
                            Duration.ofSeconds(1))
                    .register(registry);
            paymentTimers.put(outcome, timer);
        }
    }

    // Call only after the order has genuinely committed,
    // e.g., from an "after commit" callback with clear handling policy.
    public void orderCommitted() {
        ordersCreated.increment();
    }

    // Measures active jobs inside this JVM;
    // finally prevents a "stuck gauge" when the task throws an exception.
    public <T> T trackFulfillment(Callable<T> operation) throws Exception {
        activeFulfillments.incrementAndGet();
        try {
            return operation.call();
        } finally {
            activeFulfillments.decrementAndGet();
        }
    }

    // Supplier returns true if gateway approves, false if declined;
    // exceptions map to outcome ERROR and are rethrown.
    public boolean authorizePayment(Supplier<Boolean> paymentCall) {
        Timer.Sample sample = Timer.start(registry);
        PaymentOutcome outcome = PaymentOutcome.ERROR;
        try {
            boolean approved = paymentCall.get();
            outcome = approved
                    ? PaymentOutcome.APPROVED : PaymentOutcome.DECLINED;
            return approved;
        } finally {
            sample.stop(paymentTimers.get(outcome));
        }
    }
}
~~~

This example focuses on **meter lifecycle** rather than building a full payment/DB system. Real business services decide when an order commits, when fulfillment starts/ends, and which payment client is called. Never embed sensitive payment details in metrics.

### Data Flow

~~~mermaid
flowchart LR
    O["Order commit succeeds"] --> C["Counter.increment()<br/>orders.created"]
    F["Fulfillment running"] --> G["AtomicInteger + Gauge<br/>fulfillment.active"]
    P["Payment authorization"] --> T["Timer.Sample start/stop<br/>bounded outcome"]
    C --> R["Spring-managed MeterRegistry"]
    G --> R
    T --> R
    R --> A["Actuator<br/>/actuator/prometheus"]
    S["Prometheus Server"] -->|"GET per scrape_interval"| A
    S --> DB["TSDB → PromQL → Alerting/Grafana"]
~~~

**Distinguishing outcomes from technical errors:** <code>DECLINED</code> is a valid business response from the payment gateway (rejection), while <code>ERROR</code> means the call failed/threw. Both have separate SLIs; avoid lumping every payment decline into HTTP 5xx errors. If `paymentCall` returns <code>null</code> instead of a boolean, unboxing throws and records as <code>ERROR</code>; enforce non-null return contracts in real code.

## 6. Counter: Counting Completed Events, Not Measuring State

<code>Counter</code> increments only by **positive** values; never try to decrement it for cancelled orders. For committed orders:

~~~java
// Once transaction commit is confirmed:
businessMeters.orderCommitted();
~~~

When **not** to call <code>orderCommitted()</code>:

- Right when a request arrives before validation passes.
- Immediately before <code>repository.save(...)</code> if the transaction might roll back.
- On retried deliveries of the same event when idempotency isn't handled yet.
- When trying to measure pending orders: that requires a **Gauge** reading system state, not a Counter.

**Transaction boundary:** incrementing before DB commit causes over-counting if the transaction rolls back. One pattern is recording via an after-commit callback/event; with message brokers or outboxes, clarify whether the metric counts **commit events**, **processed events**, or **unique orders**—do not treat them as automatically equivalent.

**Restarts:** JVM Counters reset when the process restarts. Prometheus handles Counter resets via <code>rate()</code>/<code>increase()</code>. Never add pre-restart and post-restart raw Counter values of one instance as a durable order ledger; use a database or transactional event log as the financial source of truth.

### Choosing Metric Names

Micrometer registers the logical name:

~~~text
checkout.orders.created
~~~

Exported through the Prometheus registry, it typically normalizes to:

~~~text
checkout_orders_created_total
~~~

The <code>_total</code> suffix denotes a Counter. Do not bake <code>_total</code> into the Micrometer name when the registry naming convention appends it; verify the real exported name instead of guessing twice.

PromQL:

~~~promql
# Average committed orders per second over 5 minutes.
sum by (service) (
  rate(checkout_orders_created_total{environment="prod"}[5m])
)

# Estimated orders in 1 hour from counter growth.
sum by (service) (
  increase(checkout_orders_created_total{environment="prod"}[1h])
)
~~~

<code>increase()</code> can return **non-integers** because Prometheus extrapolates rates to window boundaries and adjusts for resets. It is a time-series estimate, **not an exact per-order transaction audit** like a business database query.

## 7. Gauge: Reading Current State and Keeping a Live Reference

With <code>Gauge</code>, Micrometer invokes the getter function **at scrape time**. The example keeps <code>AtomicInteger activeFulfillments</code> as a field on the Spring singleton. When work begins, it increments; when finished or on exception, <code>finally</code> decrements it.

~~~java
// Example invocation where the fulfillment workflow runs.
String result = businessMeters.trackFulfillment(() -> {
    // Replace with real work: reserve inventory, prepare shipment...
    return "completed";
});
~~~

Important caveats:

1. Micrometer Gauges normally hold a **weak reference** to the tracked object. Creating <code>new AtomicInteger(...)</code> locally without storing a field reference lets garbage collection reclaim it, causing the Gauge to disappear or return <code>NaN</code>.
2. Never create a new Gauge per request. Register **once** and update thread-safe state.
3. Gauges do not record intra-scrape history. If tasks start and finish between scrapes, Prometheus may never see the transient bump.
4. <code>activeFulfillments</code> counts **within one JVM**. Across multiple replicas, summing Gauges gives total active tasks across the service, provided replicas measure the same work without double-counting.
5. If async work finishes on another thread/consumer, do not decrement the Gauge when the submit method returns; decrement in the true completion callback.
6. To measure **backlog sitting in a queue/DB**, read queue size directly from the authoritative source. Counting active threads does not equal pending backlog.

Logical name <code>checkout.fulfillment.active</code> typically exports as:

~~~text
checkout_fulfillment_active
~~~

PromQL:

~~~promql
# Active fulfillments per instance.
checkout_fulfillment_active{environment="prod"}

# Total active fulfillments across the service.
sum by (service, environment) (
  checkout_fulfillment_active{environment="prod"}
)

# Peak observed state over 30 minutes, excluding short spikes between scrapes.
max_over_time(checkout_fulfillment_active{environment="prod"}[30m])
~~~

**Do not apply <code>rate(checkout_fulfillment_active[5m])</code> as if a Gauge were a request Counter.** Rate-of-change functions on Gauges answer different questions and must match a defined operational need.

## 8. Timer: Measuring Completion Time Across Both Success and Failure

In the example, <code>Timer.Sample</code> starts **before** calling the payment client. <code>finally</code> guarantees the Timer stops whether the outcome is approved, declined, or throws an exception.

~~~java
boolean approved = businessMeters.authorizePayment(
        () -> paymentGateway.authorize(/* controlled input */)
);
~~~

<code>paymentGateway</code> here represents an existing business dependency in your app, **not a class defined in this lesson**. Wire it to your project's real API before use. Never place request bodies, card numbers, tokens, or user identities into labels.

### Timers Already Include a Counter

A Timer commonly exports to Prometheus as:

~~~text
checkout_payment_authorization_seconds_count{outcome="approved"} ...
checkout_payment_authorization_seconds_sum{outcome="approved"} ...
checkout_payment_authorization_seconds_bucket{outcome="approved",le="0.3"} ...
~~~

Where:

- <code>_seconds_count</code>: completed and recorded Timer calls.
- <code>_seconds_sum</code>: cumulative seconds across recorded calls.
- <code>_seconds_bucket</code>: latency buckets when histograms are enabled, including <code>+Inf</code>.
- Other metrics such as <code>_seconds_max</code> may be emitted depending on registry version/configuration.

Because the count is already built into the Timer, **do not add an extra <code>checkout.payment.attempts</code> Counter just to count the exact same calls**. Add another Counter only if it measures a **genuinely distinct event**, such as durable payment settlement at another layer.

### Know Exactly What Duration Is Being Measured

<code>Timer.Sample</code> in the example measures from entering the wrapper method until the supplier returns or throws. If the supplier merely **submits a Future** and returns immediately, the Timer measures submission latency, **not end-to-end Future completion**. For <code>CompletableFuture</code>/Reactor, stop the sample when the async pipeline actually completes and record the true outcome—never call <code>stop()</code> right after receiving a future/publisher.

Timers reject negative durations. For unusually long-running work, consider payment client timeouts and cancellation behavior; if a task hangs indefinitely, a completion Timer emits no sample while it is stuck, whereas an in-flight Gauge or `LongTaskTimer` exposes active running tasks.

## 9. Querying Timers with PromQL: Throughput, Mean, p95, and SLO

### 9.1. Authorizations per Second

~~~promql
sum by (service, outcome) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

This query shows **completed operation frequency** by outcome, not total incoming HTTP requests. If an order retries payment twice, the Timer counts **two attempts**.

### 9.2. Call-Weighted Mean Latency

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_sum{
    environment="prod"
  }[5m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

The result is **seconds per authorization**. Output can be empty or undefined when zero calls occurred or samples are insufficient; never treat <code>NaN</code> as zero latency. Dividing total sum-rate by total count-rate yields the proper call-weighted mean; **do not take an unweighted average of per-instance means** when instances carry unequal traffic.

### 9.3. Aggregatable p95 from Histograms

When the Timer exports classic histogram buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(checkout_payment_authorization_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

<code>le</code> is the bucket upper-bound label; **preserve <code>le</code>** when aggregating classic buckets. This sums bucket rates across instances and outcomes before estimating p95. The result is a **bucket-based approximation**, not an exact quantile over raw request durations.

**Check prerequisites first:** without histogram/SLO configuration, <code>_seconds_bucket</code> may **not exist** even though `_count` and `_sum` do. In Micrometer, <code>publishPercentileHistogram()</code> enables Prometheus-aggregatable percentile buckets, and <code>serviceLevelObjectives(...)</code> adds explicit boundaries. Client-side percentiles via <code>publishPercentiles(...)</code> emit values that **cannot be aggregated across instances**; never average client-side p95s to report service-wide p95.

### 9.4. Fraction of Authorizations Completing Within 300 ms

Assuming the Timer declared a 300 ms SLO bucket:

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_bucket{
    environment="prod", le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

This returns the fraction of **recorded attempts finishing within 300 ms**, including declined/error calls if recorded. This is a **latency SLI**; if the SLO also requires payment success, define success explicitly and filter both numerator/denominator or combine both business criteria. Confirm the actual boundary label is <code>le="0.3"</code>—bucket formatting depends on registry/version output.

### 9.5. Payment Decline Ratio

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod", outcome="declined"
  }[5m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[5m])
)
~~~

This measures the **declined attempt ratio**, not technical gateway errors. Businesses often treat `declined` as a normal business outcome while `error` warrants technical alerting. Align SLIs and alerts with product definitions.

## 10. Cardinality: Measurement Dimensions Must Be Bounded

Prometheus stores a separate time series for **every unique combination of metric name and label set**. A label with millions of values inflates memory, disk, remote write, scrape time, and query cost.

Example:

~~~text
checkout_payment_authorization_seconds_count{
  outcome="approved", service="checkout", instance="pod-a"
}
~~~

Evaluate labels carefully:

| Label | Recommended? | Rationale |
|---|---|---|
| <code>outcome=approved/declined/error</code> | Yes | Well-defined, bounded value set |
| <code>service=checkout</code> | Yes | Supports service aggregation; clear source of truth |
| <code>environment=prod/staging/dev</code> | Yes | Separates environments |
| <code>region</code> from catalog | Optional | Bounded values; localizes regional failures |
| <code>payment_provider</code> from small allowlist | Optional | Only if tied to concrete operational action |
| <code>order_id</code>, <code>user_id</code>, <code>session_id</code> | **No** | Unbounded cardinality and privacy risk |
| Raw <code>http_path</code> with IDs | **No** | Every request can spawn a new series |
| <code>exception_message</code> | **No** | Free-form text potentially containing sensitive data |
| Full-catalog <code>sku</code> | Usually avoid | SKUs can be huge/dynamic; analyze cost first |

In the code example, the Timer is **pre-registered three times** (one meter per outcome). Never register a fresh Timer per order or per request with dynamic tags.

### Estimating Series Count

Suppose 20 instances, 3 outcomes, and each Timer histogram produces ~50 buckets plus count/sum/max. Approximate series count:

~~~text
20 instances × 3 outcomes × (50 buckets + count + sum + max)
= 3,180 series
~~~

This is an **illustrative estimate**: actual bucket counts depend on Micrometer/Prometheus registry, duration bounds, and histogram settings, and extra dimensions like region/provider/environment multiply further. Histograms carry a resource cost, so enable them where percentiles/SLOs deliver clear operational value.

With Micrometer, <code>minimumExpectedValue</code> and <code>maximumExpectedValue</code> clamp the published percentile-histogram range. Do not set a range so narrow that it hides important tail latency; verify real durations and out-of-range bucket behavior. Balance quantile accuracy, resource cost, and SLO needs.

## 11. Where Should Environment Labels Live? Avoiding Relabeling Conflicts

Some labels represent **business semantics** (e.g., <code>outcome</code>) while others reflect **deployment infrastructure** (e.g., <code>environment</code>, <code>region</code>, <code>instance</code>).

Here, Micrometer adds common tag <code>service=checkout</code>, while Prometheus can attach <code>environment</code> and <code>region</code> via job/discovery:

~~~yaml
scrape_configs:
  - job_name: spring-checkout
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-app:8080"]
        labels:
          environment: staging
          region: ap-southeast-1
~~~

<code>checkout-app</code> is an illustrative DNS name when Prometheus and the app share an appropriate network (such as Docker Compose). Across host, container, or Kubernetes setups, pick target addresses reachable from **where Prometheus actually runs**, not what opens in a developer's browser.

### One Source of Truth per Label

If the app exports <code>service=checkout</code> while Prometheus target relabeling sets <code>service=payment</code>, labels conflict. By Prometheus default when `honor_labels` is off, target labels win and conflicting sample labels are renamed to <code>exported_service</code>. Therefore:

- Assign clear owners for <code>service</code>, <code>environment</code>, <code>region</code>, and <code>owner_team</code>.
- Keep label contracts consistent across code, scrape/discovery, recording rules, alerts, and Grafana.
- Never enable <code>honor_labels: true</code> just to paper over a metadata ownership bug; assess label trustworthiness impact.
- Never tag sensitive data such as tokens, sessions, or customer IDs, as labels persist in TSDB and remote write.

## 12. Verifying Endpoints and Targets Layer by Layer

Once Spring Boot runs and instrumented paths have been invoked at least once:

~~~bash
# From an environment able to reach the app's Actuator endpoint:
curl -i http://localhost:8080/actuator/prometheus

# Quickly filter metrics defined in this lesson.
curl -fsS http://localhost:8080/actuator/prometheus |
  grep 'checkout_'
~~~

On Windows PowerShell where <code>curl</code> aliases to another cmdlet, invoke <code>curl.exe</code>. Commands run **from the host** only prove host reachability—not that the Prometheus container can reach the endpoint.

To diagnose meters by logical name in Spring Boot, <code>/actuator/metrics</code> helps **when explicitly enabled and secured**:

~~~text
GET /actuator/metrics/checkout.orders.created
GET /actuator/metrics/checkout.payment.authorization
~~~

Actuator's metrics endpoint expects **pre-normalized Micrometer names** (dot-separated), unlike Prometheus's underscore/suffix names. Do not leave <code>/actuator/metrics</code> open publicly just for debugging convenience.

### From Prometheus

Open **Status → Targets** and inspect <code>spring-checkout</code>:

- Is the target listed as active?
- Does Scrape URL match <code>http://checkout-app:8080/actuator/prometheus</code>?
- Is <code>up{job="spring-checkout"}</code> equal to 1 after recent scrapes?
- Does <code>Last Error</code> report DNS, connection refused, HTTP 401/403/404, timeout, or format errors?
- Are custom metrics genuinely emitted in <code>/actuator/prometheus</code>?

A target with <code>up=1</code> **does not guarantee** code executed <code>orderCommitted()</code>; pre-registered Counters may report 0, and Timers may not yet reflect expected buckets/samples until recorded. Always generate controlled lab traffic with known expected outcomes when verifying.

## 13. Alerting on Business Signals

An alert should map to a **clear operational action**, have an owner, span enough observation time, and avoid firing on a few noisy samples.

### Example 1 — High Technical Error Ratio in Payment Authorization

~~~yaml
groups:
  - name: checkout-business
    rules:
      - alert: CheckoutPaymentAuthorizationErrors
        expr: |
          (
            sum by (service, environment) (
              rate(checkout_payment_authorization_seconds_count{
                environment="prod", outcome="error"
              }[10m])
            )
            /
            clamp_min(
              sum by (service, environment) (
                rate(checkout_payment_authorization_seconds_count{
                  environment="prod"
                }[10m])
              ),
              0.000001
            )
          ) > 0.05
          and on (service, environment)
          (
            sum by (service, environment) (
              increase(checkout_payment_authorization_seconds_count{
                environment="prod"
              }[10m])
            ) > 30
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High payment authorization error ratio in {{ $labels.service }}"
          description: "Check payment provider, dependency timeouts, and recent deploys."
~~~

The 5% ratio and 30-attempt minimum in 10 minutes are **exercise values**—tune them to each service's real SLO and traffic. <code>clamp_min</code> avoids dividing by near-zero, yet **never turns missing data into success**. Monitor scrape availability and missing series separately.

### Example 2 — Active Fulfillments Exceeding Threshold

~~~yaml
- alert: CheckoutFulfillmentInFlightHigh
  expr: |
    sum by (service, environment) (
      checkout_fulfillment_active{environment="prod"}
    ) > 100
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "High concurrent fulfillment tasks in {{ $labels.service }}"
~~~

This example is a **single rule snippet** to place under <code>groups[].rules</code> in an alerting rules file, not a full Prometheus config. Tune thresholds to system capacity. Note that if a pod dies and drops out of discovery, the summed Gauge may **drop**—which does not mean the backlog or risk vanished.

### Avoiding False Alerts from Missing Data

- <code>up=0</code>: target scrape failed; check network/Actuator/registry.
- Missing <code>up</code> series: target undiscovered, relabel-dropped, or stale.
- Missing custom metric while <code>up=1</code>: path not executed yet, filtered by MeterFilter, different Prometheus name, or broken meter lifecycle.
- Empty ratio query: does not necessarily mean 0%; define explicit zero-traffic and absent-series policies per SLO.

Never rely solely on a service's own business metrics to tell whether that service is alive. Pair with infrastructure monitoring, HTTP SLIs, Prometheus scrape health, and external probes.

## 14. Testing Meter Contracts with SimpleMeterRegistry

Unit tests do not need a running Prometheus server. Micrometer provides <code>SimpleMeterRegistry</code> to assert meter names, tags, and counts/gauges in Java. Example using JUnit 5 against the Section 5 component:

~~~java
package example.checkout.metrics;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CheckoutBusinessMetersTest {

    @Test
    void countsOrdersOnlyWhenExplicitlyCommitted() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CheckoutBusinessMeters meters = new CheckoutBusinessMeters(registry);

            assertEquals(0.0, registry.get("checkout.orders.created")
                    .counter().count());
            meters.orderCommitted();
            assertEquals(1.0, registry.get("checkout.orders.created")
                    .counter().count());
        }
    }

    @Test
    void tracksLiveFulfillmentAndReleasesItOnException() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CheckoutBusinessMeters meters = new CheckoutBusinessMeters(registry);
            assertEquals(0.0, registry.get("checkout.fulfillment.active")
                    .gauge().value());

            assertThrows(IllegalStateException.class, () ->
                    meters.trackFulfillment(() -> {
                        assertEquals(1.0,
                                registry.get("checkout.fulfillment.active")
                                        .gauge().value());
                        throw new IllegalStateException("simulated failure");
                    })
            );
            assertEquals(0.0, registry.get("checkout.fulfillment.active")
                    .gauge().value());
        }
    }

    @Test
    void timesBothApprovedAndFailedPayments() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            CheckoutBusinessMeters meters = new CheckoutBusinessMeters(registry);

            assertTrue(meters.authorizePayment(() -> true));
            assertThrows(IllegalArgumentException.class,
                    () -> meters.authorizePayment(
                            () -> { throw new IllegalArgumentException("test"); }));

            assertEquals(1L,
                    registry.get("checkout.payment.authorization")
                            .tag("outcome", "approved").timer().count());
            assertEquals(1L,
                    registry.get("checkout.payment.authorization")
                            .tag("outcome", "error").timer().count());
        }
    }
}
~~~

**Limitation of this test:** `SimpleMeterRegistry` verifies Micrometer meters in memory—**it does not verify Prometheus exposition, scrape networking, registry-specific naming, histogram buckets, or TLS/Actuator security**. Add integration or staging tests to verify exported metrics and PromQL. The test snippets above were not executed during the writing of this document.

### Testing with Deliberate Traffic

In staging:

1. Start the service and record initial Counter values.
2. Simulate **one successful commit event** and verify the Counter increments by 1.
3. Run concurrent fulfillment work and verify the Gauge rises while active and returns to 0 on completion.
4. Exercise approved, declined, and exception payment paths; confirm each Timer outcome increments once.
5. Wait through several scrape intervals and verify Prometheus samples reflect the activity.
6. Confirm Timer histogram buckets exist **before** querying `histogram_quantile` or enabling latency SLO alerts.

## 15. Common Pitfalls and How to Fix Them

| Symptom | Common Cause | Fix |
|---|---|---|
| Counter exceeds DB order count | Incremented before commit, duplicate retries, multiple event deliveries | Redefine business boundary, enforce idempotency and recording point |
| Counter drops after deploy | JVM restart resets state | Use <code>rate/increase</code>; never treat raw values as durable transaction counts |
| Gauge emits <code>NaN</code> or disappears | Observed object collected by GC due to weak reference | Hold state object in a component-lifetime field |
| Gauge never returns to 0 | Missing <code>finally</code>, or async task finishes after method returns | Track true lifecycle; decrement in completion handler |
| Gauge always reads 0 under load | Work starts and finishes between scrapes | Use Counter/Timer for completions; Gauge only for live state |
| Timer missing error samples | Stopped only on success path, skipping exceptions | Use <code>try/finally</code> or completion hook |
| p95 query returns empty | Histogram buckets not enabled or wrong meter name | Check <code>_seconds_bucket</code>, registry/config |
| Service-wide p95 looks wrong | Averaging per-instance p95 values | Sum <code>rate(..._bucket)</code> by <code>le</code> first, then compute |
| Series count spikes | Raw `orderId`/`userId`/URL tags, or high-dimensional histograms | Use enums/allowlists, remove dynamic tags, cap buckets |
| <code>/actuator/prometheus</code> returns 404 | Missing registry, unexposed endpoint, or altered base path | Check dependencies, properties, and path |
| HTTP 401/403 on scrape | Spring Security/proxy requires auth | Grant read-only scrape access to Prometheus; never disable security blindly |
| <code>up=1</code> yet metric absent | Code path unexecuted, filtered meter, different Prometheus name | Compare Micrometer name, raw exposition, and meter filters |
| <code>checkout_orders_created_total</code> missing | Unexpected registry naming or duplicate suffix added | Inspect raw <code>/actuator/prometheus</code> instead of guessing |
| Alert silent when service dies | Empty ratio samples or Prometheus itself unable to evaluate | Add <code>up</code>/<code>absent</code> checks and external monitoring |
| Double-counting HTTP requests | Spring Boot already emits <code>http.server.requests</code> | Add custom metrics only for business events distinct from the HTTP layer |

## 16. Controlled Rollout Runbook

A new metric is a **long-lived data contract** that can outlive individual code releases inside TSDB, dashboards, and alert rules.

1. **Document the metric contract**: question, type, logical name, unit, business boundary, allowed labels, and owner.
2. **Audit existing instrumentation**: Spring Boot HTTP/JVM, Micrometer Observation, and SDKs; avoid duplicating identical events.
3. **Register meters safely**: inject the Spring-managed registry, pre-register counters/timers with enum labels, and hold strong Gauge state references.
4. **Test success/error/retry paths**: ensure counts/timers don't skip exceptions, Gauges don't leak, and transactions aren't miscounted.
5. **Verify endpoint and security**: expose only `prometheus` as needed, enforce network/auth/TLS, and avoid public leaks.
6. **Verify targets in Prometheus**: confirm DNS/path/port, `up=1`, metric names, and labels.
7. **Track cardinality**: monitor sample count, series churn, bucket count, and label/histogram dimensions before scaling out.
8. **Build dashboards and rules from real output**: never hardcode assumptions that all Micrometer versions emit identical suffixes or buckets.
9. **Roll out gradually by replica/region**: verify scrape success, SLIs, TSDB load, and app latency/CPU post-release.
10. **Plan rollbacks/migrations**: renaming metrics or tags requires updating recording rules, alerts, dashboards, and consumers; historical data will not rename itself.

### Acceptance Checklist

| Question | Evidence |
|---|---|
| Does the Counter measure **post-commit** events? | Unit tests and after-commit/business event logic |
| Does the Gauge track real state and clean up on exceptions? | <code>finally</code> tests, non-negative values |
| Does the Timer cover all outcomes and provide SLO buckets? | Tests, raw exposition, and PromQL |
| Do labels allow only bounded values? | Enums/allowlists and cardinality review |
| Is the endpoint secured per topology? | Network policy, Spring Security, TLS/auth |
| Does Prometheus scrape cleanly? | Targets, <code>up=1</code> |
| Are metric names and units accurate? | Raw <code>/actuator/prometheus</code> |
| Do alerts handle missing data and zero traffic? | Rule tests and monitoring runbook |
| Will rollback break legacy consumers? | Review recording/alerting rules and dashboards |

## 17. Self-Assessment Exercises with Answers

**Exercise 1 — Committed order counts.** An HTTP POST returns 202 and processes orders asynchronously, where processing can fail. Should the Counter increment in the request handler or once the order actually commits? **Answer:** after commit/confirmation event if the metric is defined as <code>orders.created</code>. To count HTTP attempts, use HTTP instrumentation or a separately defined metric—never conflate the two concepts.

**Exercise 2 — Gauge or Counter for backlog?** A queue holds 500 pending jobs and drains to 200 after processing. **Answer:** a Gauge reading authoritative queue depth. Counters only track cumulative enqueued/dequeued totals and cannot directly show current backlog without comparison.

**Exercise 3 — Gauge lost to GC.** A method passes <code>new AtomicInteger(0)</code> to Gauge registration without saving the reference. **Answer:** Micrometer holds a weak reference to the state object, so the Gauge can vanish or emit `NaN`. Store it in a component-lifetime field.

**Exercise 4 — Payment call throws.** Timer code calls <code>stop()</code> only after <code>return true</code>. **Answer:** thrown calls are never recorded, skewing throughput and latency. Wrap with <code>try/finally</code> and an error outcome.

**Exercise 5 — Mean latency.** Why is <code>rate(sum[5m]) / rate(count[5m])</code> more accurate than averaging per-instance means? **Answer:** the ratio of summed sum/count weights each instance by attempt count; simple averaging of instance means ignores unequal traffic volumes.

**Exercise 6 — Service p95.** Three instances each expose histogram buckets and individual p95 values. **Answer:** sum bucket rates preserving <code>le</code>, then call <code>histogram_quantile()</code>—never average per-instance p95s.

**Exercise 7 — <code>orderId</code> label.** You want to filter metrics for one specific order. **Answer:** never put IDs in metric labels; use logs/traces to trace specific orders and keep metrics for bounded dimensions like outcome/service/region.

**Exercise 8 — Timer already includes a Counter?** You need payment throughput. **Answer:** query <code>rate(checkout_payment_authorization_seconds_count[5m])</code>; do not create a second Counter just to count the exact same attempts.

**Exercise 9 — Actuator returns HTTP 200 yet PromQL is empty.** **Answer:** the job may not be scraping, label filters may mismatch, no events occurred yet, the meter isn't registered, or normalized names differ. Check Targets, raw exposition, names, and labels in sequence.

**Exercise 10 — Zero traffic leaves error ratio empty.** Should you coerce empty to 0 and label it success? **Answer:** not blindly. Distinguish zero valid transactions from lost metrics, and codify zero-traffic policy per SLO.

## 18. Official References

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, Spring-managed <code>MeterRegistry</code>, custom metrics, and common tags.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): <code>prometheus</code> endpoint, exposure, security, management port/base path.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counter semantics, incrementing, and avoiding Timer duplication.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): instantaneous state, weak references, and Gauge builder.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer count/sum, units, recording, and <code>Timer.Sample</code>.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): SLO buckets, aggregable histograms, and percentile limitations.
- [Micrometer — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): <code>_seconds_count</code>, <code>_seconds_sum</code>, <code>_seconds_bucket</code> series and querying.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape jobs, metrics path, labels, and timeouts.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate()</code>, <code>increase()</code>, <code>histogram_quantile()</code>, <code>clamp_min()</code>.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): consistent naming, base units, and cardinality control.

**Conclusion:** when adding business metrics to Spring Boot, decide **what you need to know and when the event genuinely occurs** before invoking Micrometer. Use Counters for committed orders, Gauges for active in-flight work, and Timers for completion duration; keep labels bounded, secure Actuator, and verify exported names/series before writing PromQL. A small, semantically crisp trio of metrics delivers far more trustworthy signals across Prometheus, TSDB, recording/alerting rules, and Grafana than thousands of poorly defined series.
