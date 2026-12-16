# Placing Logging, Metrics, and Tracing in Appropriate Adapters or Decorators

## Objectives

After this lesson, learners can:

- Distinguish the roles of logs, metrics, and distributed traces.
- Choose appropriate instrumentation boundaries without pulling observability frameworks into the domain.
- Use a decorator to measure an output port without modifying the use case.
- Design metric labels with bounded cardinality and logs that do not expose sensitive data.
- Test instrumentation using an in-memory registry and fake dependencies.

## 1. Three Signals Answer Three Different Questions

| Signal | Question | Example |
| --- | --- | --- |
| **Log** | What happened at a specific point in time? | Provider returned 503 when reading an order |
| **Metric** | How often does an event occur, and how long does it take? | Error rate 2%, p95 latency 180 ms |
| **Trace** | Which components did a request pass through, and where was it slow? | HTTP → use case → repository → external service |

Do not record the exact same details in all three places. Metrics are for observing trends and alerting; traces are for following a single request; logs retain contextual events for investigation.

## 2. Placing Instrumentation at the Right Boundary

In Clean Architecture, the domain and use cases do not need to import SLF4J, Micrometer, OpenTelemetry, or an observability vendor's API.

| Location | What to Observe |
| --- | --- |
| HTTP/message inbound adapter | Request count, status/outcome, latency, authentication failure, entry trace |
| Output adapter (database, HTTP client, broker) | Dependency latency, timeouts, retries, error status |
| Decorator around input/output port | Duration of a use case/operation and meaningful outcome |
| Domain entity/value object | Invariants and business decisions; do not call logger/metrics SDKs |
| Composition root | Configure exporters, registries, sampling, decorators, and context propagation |

Example: `GetOrder` depends on `OrderReader`. A decorator in the adapter layer wraps `OrderReader` to measure data-read latency and errors. The use case still knows only the business contract.

~~~java
// application/OrderReader.java
package example.application;

import java.util.Optional;

public interface OrderReader {
    Optional<OrderView> findById(String orderId);
}

// application/OrderView.java
package example.application;

public record OrderView(String id, String status) {}
~~~

## 3. Decorator Measuring Latency, Outcome, and Errors

The example below uses Micrometer, SLF4J 2, and the OpenTelemetry API. Metric names and labels are fixed; do not put `orderId` into metric labels. If logging an ID is needed, do so only when data policy permits.

~~~java
// adapter/observability/ObservedOrderReader.java
package example.adapter.observability;

import example.application.OrderReader;
import example.application.OrderView;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import java.util.Optional;

public final class ObservedOrderReader implements OrderReader {
    private final OrderReader delegate;
    private final MeterRegistry metrics;
    private final Tracer tracer;
    private final Logger log;

    public ObservedOrderReader(
        OrderReader delegate, MeterRegistry metrics,
        Tracer tracer, Logger log
    ) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.metrics = java.util.Objects.requireNonNull(metrics);
        this.tracer = java.util.Objects.requireNonNull(tracer);
        this.log = java.util.Objects.requireNonNull(log);
    }

    @Override
    public Optional<OrderView> findById(String orderId) {
        Timer.Sample timer = Timer.start(metrics);
        Span span = tracer.spanBuilder("order.read")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
        span.setAttribute("app.operation", "order.read");
        try (Scope ignored = span.makeCurrent()) {
            Optional<OrderView> result = delegate.findById(orderId);
            String outcome = result.isPresent() ? "found" : "missing";
            span.setAttribute("app.outcome", outcome);
            metrics.counter("app.order.reads", "outcome", outcome)
                .increment();
            log.atInfo()
                .addKeyValue("operation", "order.read")
                .addKeyValue("outcome", outcome)
                .log("Order lookup completed");
            return result;
        } catch (RuntimeException ex) {
            span.setAttribute("app.outcome", "error");
            span.setStatus(StatusCode.ERROR);
            span.recordException(ex);
            metrics.counter(
                "app.order.read.errors",
                "category", errorCategory(ex)
            ).increment();
            log.atError()
                .addKeyValue("operation", "order.read")
                .addKeyValue("outcome", "error")
                .setCause(ex)
                .log("Order lookup failed");
            throw ex;
        } finally {
            timer.stop(metrics.timer(
                "app.order.read.duration", "operation", "find_by_id"
            ));
            span.end();
        }
    }

    private static String errorCategory(RuntimeException ex) {
        // Map to a finite set; do not use arbitrary messages/IDs as labels.
        if (ex.getCause() instanceof java.net.SocketTimeoutException) return "timeout";
        if (ex instanceof IllegalArgumentException) return "invalid_input";
        return "other";
    }
}
~~~

The decorator does not alter the delegate's result or swallow its exception. It only adds observation and then returns the result or propagates the failure per the original contract. For an HTTP inbound adapter that is already auto-instrumented, do not create a duplicate span for the same request; create child spans only for operations or dependencies with distinct diagnostic value.

The composition root decides whether to wrap the adapter:

~~~java
OrderReader reader = new ObservedOrderReader(
    sqlOrderReader, meterRegistry, openTelemetry.getTracer("orders"),
    LoggerFactory.getLogger("OrderReader")
);
GetOrder getOrder = new GetOrder(reader);
~~~

When instrumentation needs to be disabled in tests or local environments, the reader can be passed directly. The domain and use cases do not need to know the decorator exists.

## 4. Metric Labels Must Have Bounded Cardinality

Metrics typically create one time series per label combination. Arbitrary values cause the number of series to grow without bound, increasing memory usage and storage cost.

**Use labels with a small value set:**

- `operation`: `find_by_id`, `create`, `cancel`;
- `outcome`: `success`, `missing`, `rejected`, `error`;
- `dependency`: `orders_db`, `rate_provider`;
- `error_category`: `timeout`, `unavailable`, `invalid_response`.

**Do not use as metric labels:**

- order/customer/user ID;
- email, IP, full URL, or query string;
- exception message;
- raw SQL, trace ID, or request ID.

These values can be nearly unique per request. If you need to look up a specific transaction, use trace/log correlation or controlled log querying tools.

Useful metrics for the decorator:

| Metric | Type | Purpose |
| --- | --- | --- |
| `app.order.reads` | Counter | Number of reads by outcome |
| `app.order.read.errors` | Counter | Number of errors by cause category |
| `app.order.read.duration` | Timer/Histogram | Latency distribution, p95/p99 |
| `app.order.read.in_flight` | Gauge | Number of in-flight operations, if genuinely needed |

Do not implement a gauge via manual increments/decrements if a safe instrumentation or concurrency primitive can be used instead. Choose buckets/histograms and retention based on alerting needs rather than enabling every metric by default.

## 5. Structured Logging and Data Protection

Logs should record meaningful events, outcomes, operations, and correlation context. Example:

~~~json
{
  "level": "WARN",
  "event": "dependency_call_failed",
  "operation": "order.read",
  "dependency": "orders_db",
  "error_category": "timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This is an illustrative structure; the trace ID should be added by tracing/log correlation integration rather than generating a separate ID manually. Do not log access tokens, passwords, payment data, session cookies, or full request/response bodies. Resource IDs should be logged only when there is an investigative reason and data policy allows it; avoid logging personal data directly.

Do not log the same error at every layer. The adapter logs sufficient technical context once; upper layers can translate the failure into a response or business outcome without re-logging the same stack trace. Log internal exceptions in a controlled manner, while messages sent to users should only contain safe codes or explanations.

## 6. Tracing and Context Propagation Across Adapters

A trace consists of multiple spans. Inbound HTTP instrumentation creates the root span; a decorator can create a span for the use case; HTTP/database client instrumentation creates dependency spans. Spans should have stable names and low-cardinality attributes.

For messages or background jobs:

1. The producer injects trace context into message headers following the W3C Trace Context standard.
2. The consumer extracts the context before processing.
3. The consumer creates a message-processing span linked to the received context.
4. When handing off to a new queue/job or processing much later, consider span links instead of keeping a parent span open for too long.

Do not rely on a hand-rolled `ThreadLocal` to propagate context across executors or reactive pipelines. Use OpenTelemetry context propagation or the corresponding integration. If trace sampling drops a trace, logs and metrics must still be sufficient to observe overall errors.

## 7. Testing Decorators Without a Real Exporter

Use `SimpleMeterRegistry` and a fake reader to verify counters and timers. The tracer can use `OpenTelemetry.noop()` for metric unit tests; test span attributes and exception recording separately with an in-memory span exporter in integration tests.

~~~java
import example.application.*;
import example.adapter.observability.ObservedOrderReader;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.opentelemetry.api.OpenTelemetry;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

class ObservedOrderReaderTest {
    @Test
    void recordsFoundOutcomeAndDuration() {
        OrderReader fake = id ->
            Optional.of(new OrderView(id, "PLACED"));
        var registry = new SimpleMeterRegistry();
        var reader = new ObservedOrderReader(
            fake, registry, OpenTelemetry.noop().getTracer("test"),
            LoggerFactory.getLogger("test")
        );

        var result = reader.findById("order-1");

        assertTrue(result.isPresent());
        assertEquals(1, registry.counter(
            "app.order.reads", "outcome", "found"
        ).count());
        assertEquals(1, registry.get("app.order.read.duration")
            .tag("operation", "find_by_id").timer().count());
    }

    @Test
    void recordsErrorAndRethrowsOriginalFailure() {
        var failure = new IllegalStateException("database unavailable");
        OrderReader fake = id -> { throw failure; };
        var registry = new SimpleMeterRegistry();
        var reader = new ObservedOrderReader(
            fake, registry, OpenTelemetry.noop().getTracer("test"),
            LoggerFactory.getLogger("test")
        );

        var thrown = assertThrows(
            IllegalStateException.class,
            () -> reader.findById("order-1")
        );

        assertSame(failure, thrown);
        assertEquals(1, registry.counter(
            "app.order.read.errors", "category", "other"
        ).count());
        assertEquals(1, registry.get("app.order.read.duration")
            .tag("operation", "find_by_id").timer().count());
    }
}
~~~

These tests prove the decorator records metrics on both success and exception, and does not alter the original exception. When testing logs, use an in-memory appender to check required fields and confirm sensitive tokens/bodies do not appear. When testing tracing, use `InMemorySpanExporter` to verify the span ends, has status ERROR, and records the exception event.

## 8. Boundary Testing Matrix

| Scope | What to Verify |
| --- | --- |
| Decorator unit | Counter/timer, outcome, exception propagation |
| Log test | Structured fields, correlation ID, redaction |
| Trace test | Parent/child or link, status, context propagation |
| HTTP adapter integration | Request span, dependency span, status, and latency |
| Message consumer integration | Context extraction, message-processing span, retry/dead-letter |
| Production smoke | Exporter endpoint, sampling, dashboards, and alerts working |

## 9. Review Checklist

- [ ] Domain/entities do not import logging, metrics, or tracing SDKs.
- [ ] Instrumentation lives in inbound/outbound adapters or meaningful decorators.
- [ ] No duplicate spans are created alongside auto-instrumentation.
- [ ] Metric labels have bounded cardinality and contain no arbitrary IDs.
- [ ] Logs are structured and contain no unnecessary secrets/PII.
- [ ] Trace context is propagated across HTTP/message/async boundaries.
- [ ] Errors are logged once at the layer with sufficient context.
- [ ] Tests use in-memory registries/exporters without depending on a live observability backend.

## Key Takeaways

**Logs explain events, metrics show trends, and traces show the path of a request.** Place them in adapters or decorators where technical boundaries can be observed without pulling SDKs into the domain or use cases. Keep metric labels low-cardinality, logs safe, and trace context flowing across adapters.

Instrumentation must add diagnostic capability without changing business behavior. Test decorators with fakes and in-memory registries; test propagation and exporters in integration or smoke tests.
