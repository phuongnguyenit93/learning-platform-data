# Measuring Use Case Outcomes, Processing Duration, and Errors Across Boundaries

## 1. Observing the System from a Use Case Perspective

An endpoint returning HTTP 200 is not enough to conclude that a business operation succeeded. A request may be valid, yet the use case cannot find the order, rejects the operation per domain rules, or hits an error calling the database. To understand the system, you need to observe **business outcomes**, **processing duration**, and **errors** at the boundaries.

Three complementary signals:

- **Metrics:** execution counts, rates per outcome, latency, and error counts over time. Used for detecting trends, setting alerts, and tracking SLIs/SLOs.
- **Logs:** contextual events for investigating a specific execution.
- **Traces:** chains of spans showing how a request travels through HTTP, use case, repository, database, or external services.

```mermaid
flowchart LR
    HTTP["HTTP inbound adapter"]
    UC["Application use case"]
    PORT["Output port"]
    DB["Database adapter"]
    STORE[("Database")]
    HTTP --> UC --> PORT --> DB --> STORE
    HTTP -. server metrics / span .-> OBS["Metrics, logs, traces"]
    UC -. outcome / duration / error .-> OBS
    DB -. dependency duration / error .-> OBS
```

This lesson belongs to the **Observability** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module focuses on separating business policy from UI, database, and frameworks according to the Dependency Rule; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems remain easy to change.

After this lesson, you can choose metrics for outcomes/latency/errors, place instrumentation at application and adapter boundaries, link logs with traces, avoid high-cardinality metrics, and test instrumentation with an in-memory registry.

## 2. Defining Outcomes Before Measuring

Example cancel-order use case:

| Outcome | Meaning | Observation Category |
| --- | --- | --- |
| `success` | Order was cancelled | Business completion |
| `not_found` | No order exists with the requested ID | Unsuccessful business result |
| `rejected` | Order exists, but its state does not allow cancellation | Rejected per domain rule |
| `error` | Database, dependency, or unexpected failure | Technical error |

Do not lump every case into a single `error` metric. A request rejected because the order has already shipped is a predictable business result; a database timeout is a technical error needing investigation. Distinguishing them ensures dashboards and alerts reflect true service health.

Choose a small set of metrics:

| Metric | Type | Controlled Tags | Purpose |
| --- | --- | --- | --- |
| `use_case.executions` | Counter | `use_case`, `outcome` | Execution count by outcome |
| `use_case.duration` | Timer | `use_case`, `outcome` | Processing duration distribution |
| `adapter.calls` | Counter | `adapter`, `operation`, `outcome` | Dependency call count |
| `adapter.duration` | Timer | `adapter`, `operation`, `outcome` | Latency at outer boundaries |

Micrometer's `Timer` also provides count and total time; a dedicated counter here helps dashboards display use case execution counts clearly. For latency, track p50/p95/p99 or histograms rather than looking only at the mean: a small number of very slow requests can be hidden in an average.

## 3. Placing Instrumentation Outside Business Policy

The application should keep its contract and business rules intact. You can wrap the input port with a decorator in the adapter/observability layer:

- The inbound adapter invokes the instrumented input port.
- The decorator measures duration, records the outcome, and rethrows the original exception.
- The interactor still depends only on output ports.
- The composition root wires the decorator with the interactor and `MeterRegistry`.

Thus, Micrometer does not become a dependency of the domain or use case. The outer layer depends on the inner input port, conforming to the Dependency Rule.

### 3.1. Input Port and Outcomes

```java
// example/application/CancelOrderCommand.java
package example.application;

public record CancelOrderCommand(String orderId) {
    public CancelOrderCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
    }
}
```

```java
// example/application/CancelOrderResult.java
package example.application;

public record CancelOrderResult(String orderId, String status) {}
```

```java
// example/application/CancelOrderInputPort.java
package example.application;

public interface CancelOrderInputPort {
    CancelOrderResult execute(CancelOrderCommand command);
}
```

Assume the domain/application defines two exceptions with stable meanings:

```java
// example/application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(String orderId) {
        super("Order not found");
    }
}
```

```java
// example/domain/OrderCancellationRejected.java
package example.domain;

public final class OrderCancellationRejected extends RuntimeException {
    public OrderCancellationRejected() {
        super("Order status does not allow cancellation");
    }
}
```

```java
// example/domain/Order.java
package example.domain;

public record Order(String id, String status) {
    public Order cancel() {
        if (!"CREATED".equals(status) && !"CONFIRMED".equals(status)) {
            throw new OrderCancellationRejected();
        }
        return new Order(id, "CANCELLED");
    }
}
```

```java
// example/application/OrderRepository.java
package example.application;

import example.domain.Order;

public interface OrderRepository extends OrderReader {
    void save(Order order);
}
```

```java
// example/application/CancelOrderInteractor.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class CancelOrderInteractor implements CancelOrderInputPort {
    private final OrderRepository orders;

    public CancelOrderInteractor(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public CancelOrderResult execute(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));
        Order cancelled = order.cancel();
        orders.save(cancelled);
        return new CancelOrderResult(cancelled.id(), cancelled.status());
    }
}
```

Exceptions represent outcomes per the contract. Do not turn exception messages, order IDs, customer IDs, or user information into metric tags.

### 3.2. Decorator Measuring Count, Latency, and Outcome

Use Micrometer Core; with Spring Boot, `MeterRegistry` can be obtained from Actuator/Micrometer configuration. Place the decorator in an adapter package, not in the domain:

Example Gradle dependencies for a Spring Boot application and tests:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

```java
// example/adapter/observability/MeasuredCancelOrderInputPort.java
package example.adapter.observability;

import example.application.CancelOrderCommand;
import example.application.CancelOrderInputPort;
import example.application.CancelOrderResult;
import example.application.OrderNotFound;
import example.domain.OrderCancellationRejected;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;

public final class MeasuredCancelOrderInputPort
        implements CancelOrderInputPort {
    private static final String USE_CASE = "cancel_order";

    private final CancelOrderInputPort delegate;
    private final MeterRegistry metrics;

    public MeasuredCancelOrderInputPort(
            CancelOrderInputPort delegate, MeterRegistry metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public CancelOrderResult execute(CancelOrderCommand command) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "error";
        try {
            CancelOrderResult result = delegate.execute(command);
            outcome = "success";
            return result;
        } catch (OrderNotFound ex) {
            outcome = "not_found";
            throw ex;
        } catch (OrderCancellationRejected ex) {
            outcome = "rejected";
            throw ex;
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            metrics.counter(
                    "use_case.executions",
                    "use_case", USE_CASE,
                    "outcome", outcome).increment();
            sample.stop(metrics.timer(
                    "use_case.duration",
                    "use_case", USE_CASE,
                    "outcome", outcome));
        }
    }
}
```

The decorator does not swallow exceptions: callers still receive the exact error thrown by the interactor. `outcome` takes only four fixed values, keeping the number of time series bounded. `Timer.Sample` starts before calling the delegate and stops in `finally`, so both successes and failures are measured.

In large systems, standardize a shared list of outcome/error categories so dashboards do not end up with near-duplicate tags like `not-found`, `not_found`, and `missing`.

## 4. Measuring Further at Outbound Adapter Boundaries

Use case metrics tell you how long the entire business operation took. They do not by themselves show whether time was spent in the database, cache, or external API. Wrap output ports in the adapter layer to measure each dependency separately:

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

```java
// example/adapter/observability/MeasuredOrderReader.java
package example.adapter.observability;

import example.application.OrderReader;
import example.domain.Order;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.Optional;

public final class MeasuredOrderReader implements OrderReader {
    private final OrderReader delegate;
    private final MeterRegistry metrics;

    public MeasuredOrderReader(OrderReader delegate, MeterRegistry metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public Optional<Order> findById(String orderId) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "error";
        try {
            Optional<Order> result = delegate.findById(orderId);
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            metrics.counter(
                    "adapter.calls",
                    "adapter", "order_reader",
                    "operation", "find_by_id",
                    "outcome", outcome).increment();
            sample.stop(metrics.timer(
                    "adapter.duration",
                    "adapter", "order_reader",
                    "operation", "find_by_id",
                    "outcome", outcome));
        }
    }
}
```

`not_found` at the adapter describes an empty query result; it is not necessarily a technical error. If an adapter calls multiple databases or APIs, use fixed adapter/operation names to distinguish them. Do not add full URLs, SQL, order IDs, or per-tenant table names to tags.

### 4.1. Wiring the Decorator at the Composition Root

The composition root is the only place that needs to know concrete implementations and decorators:

```java
// example/bootstrap/ObservabilityConfiguration.java
package example.bootstrap;

import example.adapter.observability.MeasuredCancelOrderInputPort;
import example.application.CancelOrderInputPort;
import example.application.CancelOrderInteractor;
import example.application.OrderRepository;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObservabilityConfiguration {
    @Bean
    CancelOrderInputPort cancelOrderInputPort(
            OrderRepository orders, MeterRegistry metrics) {
        CancelOrderInputPort interactor = new CancelOrderInteractor(orders);
        return new MeasuredCancelOrderInputPort(interactor, metrics);
    }
}
```

`CancelOrderInteractor` and `OrderRepository` are contracts/implementations of the application module. This example only illustrates the decorator wiring point; production configuration must register the proper repository adapter and avoid declaring a second `CancelOrderInputPort` bean that causes ambiguity.

## 5. Traces and Logs to Follow a Single Request

Metrics tell you **what is happening broadly**; traces and logs help answer **where a specific request went**.

A trace typically contains spans:

1. HTTP server span at the inbound adapter.
2. Use case span when executing the application interactor.
3. Database/client span at the outbound adapter.
4. Remote service or messaging span if the use case triggers external calls.

Preserve trace context across calls using system instrumentation/propagation (for example, W3C Trace Context with `traceparent`). When publishing a message, inject trace context into message headers; the consumer extracts context so the trace continues across async boundaries. Do not generate a new trace ID in each adapter, as that breaks the link between spans.

Structured logs at useful checkpoints:

```json
{
  "event": "use_case.completed",
  "use_case": "cancel_order",
  "outcome": "rejected",
  "duration_ms": 18,
  "trace_id": "trace-id-from-context"
}
```

This is an illustrative example; `trace_id` must come from the active tracing context, not a fabricated dummy value. Log technical errors with stack traces at the appropriate boundary; do not log entire request bodies, access tokens, secrets, payment data, or exception messages that may contain sensitive information.

Do not put `trace_id`, `span_id`, order ID, user ID, email, or request ID into metric labels. Values with unbounded possibilities create **high cardinality**, increasing memory/time-series consumption and making the metrics system hard to operate. They belong in logs/traces with appropriate retention policies and access controls.

## 6. Choosing Metrics and Setting Meaningful Alerts

For each use case, start with these questions:

- How many times is it called over a time window?
- What percentage succeeds, is rejected, is not found, or hits a technical error?
- Does p95/p99 latency exceed the target?
- Which boundary accounts for the largest share of time?
- Do dependency errors spike at the same time as use case errors?

| Observation | May Indicate | Investigation Step |
| --- | --- | --- |
| Use case latency rises, adapter latency stable | Slow logic, locks, or processing inside the application | Inspect internal trace spans and profiling |
| Use case and database adapter both slow | Database or query is the bottleneck | Check queries, connection pool, locks, and DB telemetry |
| `rejected` rate rises, latency normal | Business data/state changed or clients calling incorrectly | Break down outcome by operation type and filtered logs |
| `error` rate rises alongside dependency timeouts | Dependent system is degraded | Check traces and metrics for that dependency |
| p99 rises while p50 stays stable | A small subset of requests is slow | Analyze sample traces and anonymized payload distribution |

Do not trigger alerts on a single brief spike. Combine error rate, latency, and a time window aligned with your SLO. Outcomes `rejected`/`not_found` should be treated as alerts only if the product contract defines them as anomalies.

## 7. Testing Instrumentation with SimpleMeterRegistry

Test decorators with `SimpleMeterRegistry` to verify counters, timers, and tags without needing a Prometheus server or Spring context.

### 7.1. Testing Success, Rejection, and Technical Error

```java
// test/example/adapter/observability/MeasuredCancelOrderInputPortTest.java
package example.adapter.observability;

import example.application.CancelOrderCommand;
import example.application.CancelOrderInputPort;
import example.application.CancelOrderResult;
import example.application.OrderNotFound;
import example.domain.OrderCancellationRejected;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MeasuredCancelOrderInputPortTest {
    private static final CancelOrderCommand COMMAND =
            new CancelOrderCommand("O-100");

    @Test
    void recordsSuccessfulExecutionAndDuration() {
        var registry = new SimpleMeterRegistry();
        CancelOrderInputPort delegate =
                command -> new CancelOrderResult(command.orderId(), "CANCELLED");
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        CancelOrderResult result = measured.execute(COMMAND);

        assertEquals("CANCELLED", result.status());
        assertEquals(1.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "success").count());
        assertEquals(1L, registry.timer(
                "use_case.duration",
                "use_case", "cancel_order",
                "outcome", "success").count());
        registry.close();
    }

    @Test
    void recordsBusinessRejectionAndRethrowsOriginalException() {
        var registry = new SimpleMeterRegistry();
        var expected = new OrderCancellationRejected();
        CancelOrderInputPort delegate = command -> { throw expected; };
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        OrderCancellationRejected actual = assertThrows(
                OrderCancellationRejected.class,
                () -> measured.execute(COMMAND));

        assertSame(expected, actual);
        assertEquals(1.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "rejected").count());
        assertEquals(1L, registry.timer(
                "use_case.duration",
                "use_case", "cancel_order",
                "outcome", "rejected").count());
        registry.close();
    }

    @Test
    void recordsMissingOrderSeparatelyFromTechnicalError() {
        var registry = new SimpleMeterRegistry();
        CancelOrderInputPort delegate =
                command -> { throw new OrderNotFound(command.orderId()); };
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        assertThrows(OrderNotFound.class, () -> measured.execute(COMMAND));

        assertEquals(1.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "not_found").count());
        assertEquals(0.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "error").count());
        registry.close();
    }

    @Test
    void recordsUnexpectedFailureAndRethrowsIt() {
        var registry = new SimpleMeterRegistry();
        var expected = new IllegalStateException("database unavailable");
        CancelOrderInputPort delegate = command -> { throw expected; };
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> measured.execute(COMMAND));

        assertSame(expected, actual);
        assertEquals(1L, registry.timer(
                "use_case.duration",
                "use_case", "cancel_order",
                "outcome", "error").count());
        registry.close();
    }
}
```

These tests verify that instrumentation does not alter the use case's result or substitute its exception, and that each branch is recorded under its own outcome. You can add assertions for `totalTime` or histograms when testing percentile configuration; do not assert an exact duration because runtime depends on the environment.

### 7.2. Testing the Adapter Boundary

```java
// test/example/adapter/observability/MeasuredOrderReaderTest.java
package example.adapter.observability;

import example.application.OrderReader;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MeasuredOrderReaderTest {
    @Test
    void recordsEmptyLookupAtRepositoryBoundary() {
        var registry = new SimpleMeterRegistry();
        OrderReader delegate = id -> Optional.empty();
        var measured = new MeasuredOrderReader(delegate, registry);

        assertTrue(measured.findById("O-404").isEmpty());
        assertEquals(1.0, registry.counter(
                "adapter.calls",
                "adapter", "order_reader",
                "operation", "find_by_id",
                "outcome", "not_found").count());
        assertEquals(1L, registry.timer(
                "adapter.duration",
                "adapter", "order_reader",
                "operation", "find_by_id",
                "outcome", "not_found").count());
        registry.close();
    }

    @Test
    void recordsDependencyFailureAndPropagatesIt() {
        var registry = new SimpleMeterRegistry();
        var expected = new IllegalStateException("database unavailable");
        OrderReader delegate = id -> { throw expected; };
        var measured = new MeasuredOrderReader(delegate, registry);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> measured.findById("O-500"));

        assertSame(expected, actual);
        assertEquals(1L, registry.timer(
                "adapter.duration",
                "adapter", "order_reader",
                "operation", "find_by_id",
                "outcome", "error").count());
        registry.close();
    }
}
```

These two tests verify that the adapter distinguishes an empty query result from a dependency failure and leaves the original exception intact. They do not test SQL; separate integration tests verify actual queries and database behavior.

## 8. Common Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Measuring only HTTP status | Misses business outcomes and dependency errors | Measure at input ports and outbound boundaries |
| Grouping rejections with technical exceptions | False alerts and hard-to-understand product behavior | Use distinct outcome categories |
| Tagging with order/user/trace ID | Unbounded cardinality growth | Use only small-set dimensions |
| Logging entire payloads | Risk of leaking PII/secrets | Log event type, outcome, and approved IDs |
| Looking only at average latency | Hides slow requests in the tail | Track p95/p99 and histograms |
| Creating separate trace IDs per adapter | Breaks links between spans | Propagate context across HTTP/messages |
| Instrumenting domain with framework APIs | Domain depends on infrastructure | Use decorators in adapters/composition root |
| Swallowing exceptions so metrics do not report errors | Caller thinks processing succeeded | Record metric, then rethrow the original exception |

## 9. Implementation Checklist

1. Does every use case have clearly defined outcomes for success, rejected, not found, and technical error?
2. Are there counters/timers for execution counts and latency?
3. Are there separate metrics at repository/client boundaries to pinpoint bottlenecks?
4. Do tags use only fixed values without IDs or user data?
5. Does the decorator preserve the result and rethrow the original exception?
6. Does trace context flow through inbound, use case, and outbound adapters?
7. Are logs structured with correlation/trace IDs and free of unnecessary secrets/PII?
8. Do dashboards track p95/p99, error rate, and business outcomes?
9. Do unit tests use `SimpleMeterRegistry` to verify success/rejection/not-found/error?
10. Does integration/production telemetry verify database and remote client instrumentation?

## 10. Self-Assessment Exercises

**Exercise A — Classifying outcome.** When a customer requests cancellation of an already-shipped order, should it be tagged as outcome `error` or `rejected`?

*Hint:* It is `rejected` per business rules; do not equate it with a database failure.

**Exercise B — Cardinality.** Why should `order_id` and `trace_id` not be added as metric tags?

*Hint:* Both values can be nearly unique per request, multiplying the number of time series. Put them in logs/traces instead.

**Exercise C — Finding a bottleneck.** Use case p95 rises while database adapter p95 stays flat. What additional data should you inspect?

*Hint:* Trace spans and internal processing time between boundaries; check locks, CPU, or application logic.

**Exercise D — Exceptions.** A decorator records an error and then returns `null` so the request does not fail. Why is this wrong?

*Hint:* It alters the contract and hides the failure from the caller. Record telemetry and rethrow the original exception.

## 11. Key Takeaways

**Measuring observability at boundaries tells you what outcome a use case produced, how long it took, and where failures occurred.** Metrics aggregate outcomes/latency/errors; logs retain structured context; traces connect spans from inbound adapters through use cases to dependencies.

Place instrumentation using decorators in the outer ring so the domain and application do not depend on Micrometer or tracing frameworks. Use low-cardinality outcomes and tags, preserve results/exceptions, propagate trace context across boundaries, and test metrics with an in-memory registry. Dashboards will then reflect both technical health and business outcomes without leaking data or breaking the Dependency Rule.
