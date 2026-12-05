# Reading Duration and Errors on Module Spans

In a **Spring Boot** application using **Spring Modulith**, a trace can show a request entering the `orders` module, then calling the `payments` module, and finally publishing an event for `inventory`. Trace readers usually look straight at two details: **duration** (how long it took) and **error** (whether something failed). Yet without understanding span start/end boundaries, parent–child relationships, and how errors are recorded, it is easy to blame all latency on one module or mistakenly conclude a business flow succeeded.

This lesson belongs to the **Module spans** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. It places reading duration and errors within the broader goal: using the **module graph**, **Actuator**, **event metrics**, **tracing**, and **context propagation** to compare application module boundaries against actual runtime system behavior.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Identify a **module entry span** accurately and read `module.identifier`, `module.method`, and `module.invocation-type`.
2. Compute duration from start/end timestamps and distinguish **elapsed time** from **CPU time**.
3. Analyze nested spans, especially the difference between **inclusive duration** and **self time**.
4. Read `UNSET`, `ERROR`, `OK`, exception events, and cases where the application handles errors without the span reporting an error.
5. Identify where to investigate from a slow or failed trace, avoiding misattribution when only some spans are present.
6. Distinguish synchronous module errors, asynchronous listener errors, and HTTP server span errors.
7. Set up a Spring Modulith lab with tracing to cross-check observed metrics against code.

## 2. What Is a Module Span and Where Does It Sit in a Trace?

In OpenTelemetry, a **span** describes a unit of work with a name, start/end timestamps, duration, attributes, events, status, trace ID, span ID, and parent info. Spans form a causal structure inside a trace, rendered as a tree or **waterfall**.

Spring Modulith provides a mechanism to create **module entry spans** at instrumented entry points of an application module's API. According to official documentation, Spring components belonging to a module's API are decorated with an aspect to intercept calls and create Micrometer spans. Example:

~~~text
HTTP POST /orders                         [HTTP server span]
└── orders: placeOrder(...)                [module entry span]
    └── payments: charge(...)              [module entry span]
        └── HTTP POST /payment-gateway     [HTTP client span, if instrumented]
~~~

**"Entry" refers to entering a module, not the root of the entire trace.** An HTTP server span can be the parent of a module entry span; a module entry span can also be the parent of a span entering another module.

### 2.1. Attributes of a Module Entry Span

Spring Modulith documents these tags:

| Span attribute | Meaning | Illustrative value |
| --- | --- | --- |
| `module.identifier` | Technical ID of the application module | `orders` |
| `module.name` | Module name | `Orders` |
| `module.invocation-type` | Way into the module | `bean` or `event listener` |
| `module.method` | Method at the entry point | `placeOrder` |

These attributes help **identify the exact span to inspect**. Do not rely solely on displayed span names, as names can vary by instrumentation version or convention.

### 2.2. Other Observed Fields Not Defined Exclusively by Modulith

| Field / info | Role |
| --- | --- |
| `traceId` | Links spans belonging to one trace |
| `spanId` | Identifies one span within the trace |
| `parentSpanId` | Identifies the parent span to build the causal tree |
| Start timestamp / End timestamp | Start/end markers recorded by the tracing tool |
| Duration | Execution time window of the span |
| Span status | `UNSET`, `ERROR`, or `OK` per OpenTelemetry |
| Events | Events recorded on the span, potentially including `exception` |
| Span attributes | Additional operation metadata, e.g., module and some HTTP/DB fields |

Exact display names of fields vary between Zipkin, Jaeger, and Tempo. Distinguish **raw data** (status, timestamps, attributes) from how a UI styles them with custom colors or labels.

## 3. Reading Duration: Which Time Interval Does a Span Measure?

**Duration = EndTimestamp − StartTimestamp.**

In OpenTelemetry, timestamps are typically exported at high precision (such as nanoseconds); tracing tools convert them to ms or s. This is **elapsed/wall-clock time** for the instrumented operation, not CPU time consumed by the module by default.

Example of a module entry span:

~~~text
Span: orders.placeOrder
Start: 10:15:20.120
End:   10:15:20.570
Duration: 450 ms
~~~

Accurate conclusion: **the operation represented by span `orders.placeOrder` lasted 450 ms** on the instrumentation's clock.

From 450 ms alone, you cannot conclude:

- CPU in `orders` code ran for 450 ms.
- The `orders` database is slow.
- Every `placeOrder` call takes 450 ms.
- User-perceived latency was only 450 ms.
- `orders` definitely has a bug because duration is high.

One span can include network waits, database queries, locks, child modules, transactions, external APIs, and uninstrumented steps.

### 3.1. Parent Span Duration Includes Child Span Time

Suppose a request trace has relative timestamps measured from when the HTTP request arrived:

| Span | Start | End | Duration |
| --- | ---: | ---: | ---: |
| `HTTP POST /orders` | 0 ms | 600 ms | **600 ms** |
| `orders.placeOrder` | 40 ms | 540 ms | **500 ms** |
| `payments.charge` | 130 ms | 450 ms | **320 ms** |
| `HTTP payment gateway` | 170 ms | 400 ms | **230 ms** |

Relative waterfall:

~~~text
Time (ms)        0       100      200      300      400      500      600
                 |--------|--------|--------|--------|--------|--------|
HTTP POST        [=====================================================] 600
orders               [============================================]       500
payments                     [=============================]              320
gateway                          [=====================]                   230
~~~

**Do not add 600 + 500 + 320 + 230 to compute total latency.** Those intervals are nested inside one another. The user waited roughly 600 ms in this illustrative HTTP request, not 1,650 ms.

With synchronous flow and the ordering in the table, `orders`'s 500 ms **includes** `payments`'s 320 ms; `payments` includes 230 ms waiting on the gateway.

### 3.2. Inclusive Duration and Self Time

- **Inclusive duration:** total duration of the span, including time spent inside child spans.
- **Self time / exclusive time (estimated):** the portion of the span's time not covered by **observed direct child spans**, after accounting for overlapping intervals.

In a simple example where each parent has strictly **one synchronous child fully contained inside the parent**:

~~~text
Estimated self time of orders = 500 ms - 320 ms = 180 ms
Estimated self time of payments = 320 ms - 230 ms = 90 ms
~~~

These two figures **do not measure CPU time**. They can still include lock waits, serialization, uninstrumented DB queries, business logic, I/O without dedicated spans, and instrumentation overhead.

If a parent has multiple children **running concurrently with overlap**, you cannot subtract the sum of child durations. You must take the **union of child intervals intersecting the parent**. If any child went unrecorded, estimated self time will appear higher than reality.

For example, a 500 ms parent has two 300 ms children that overlap by 200 ms:

~~~text
Union coverage of two children = 300 + 300 - 200 = 400 ms
Estimated self time of parent = 500 - 400 = 100 ms
~~~

Mechanically subtracting `500 - (300 + 300)` gives **−100 ms**, a clear sign of a flawed calculation.

### 3.3. When a Child Outlives Its Parent

OpenTelemetry allows a child span to keep running after its parent span has ended, especially with asynchronous tasks. Therefore, never assume every child sits wholly within its parent's time window.

~~~text
orders.placeOrder      [-----------]                     (200 ms)
inventory.listener        [----------------------------]   (450 ms)
~~~

If a listener runs after the HTTP response returns, **the listener's 450 ms must not be added to HTTP wait time**. To analyze end-to-end duration of a workflow spanning events, define clear **workflow start/end markers**, trace links, and measurement rules distinct from single-request latency.

## 4. Reading Errors: Span Status Differs from Business Outcome

OpenTelemetry defines three status values for a span:

| Status | Meaning | Cautious interpretation |
| --- | --- | --- |
| `UNSET` | Default; instrumentation has not set an explicit status | **Does not mean confirmed success** |
| `ERROR` | Operation flagged as failed | Inspect exception/events/attributes and context to understand why |
| `OK` | Operation explicitly confirmed successful per instrumentation convention | Does not mean the entire business flow or other modules succeeded |

Many instrumentation libraries leave status as `UNSET` when no error is detected; that is normal behavior in OpenTelemetry. Never read every neutral-colored span as `OK` if the backend did not record that value.

**Span status evaluates the span's operation**, not a mirror of HTTP status codes or "order status." A declined payment can be a valid domain outcome returned with a normal response; conversely, an unhandled exception can mark an operation `ERROR`.

### 4.1. Exception Events Differ from Span Status

When instrumentation records an exception, the span can include an event named `exception` with attributes, subject to data policies and export limits:

- `exception.type`: class/name of the error.
- `exception.message`: error message, possibly filtered or truncated.
- `exception.stacktrace`: stack trace, possibly truncated or omitted for cost and security.

By OpenTelemetry convention, an exception **should be recorded on a span when unhandled as the span ends and resulting in `ERROR` status**. Calling the exception-recording API **does not replace** setting `ERROR` status when instrumentation marks failure; depending on the library, you may see the event, the status, or both.

Illustrative display example:

~~~text
Span: payments.charge
module.identifier: payments
module.invocation-type: bean
duration: 120 ms
status: ERROR
event: exception
  exception.type: java.lang.IllegalStateException
  exception.message: Payment provider unavailable
~~~

This is an explanatory layout, **not JSON claiming every backend returns these exact fields and naming**.

### 4.2. HTTP Errors and Module Errors Can Differ

Suppose `OrderService.placeOrder()` calls `PaymentService.charge()`, and `PaymentService` throws an exception. Several outcomes are possible:

1. The exception **escapes `PaymentService`**: the `payments` module entry span can be marked as an error by instrumentation.
2. `OrderService` **catches the error and transitions the order to `PAYMENT_FAILED`**: the `orders` module entry span may finish normally, depending on instrumentation and handling.
3. The controller returns HTTP **409 Conflict** to express business state: the HTTP server span may not carry `ERROR` status, depending on HTTP instrumentation conventions and error handling.
4. If the error goes unhandled and produces HTTP **500**, the HTTP span is typically flagged as an error by HTTP server instrumentation; still, do not guess child span statuses without opening the trace.

Thus:

**HTTP status 4xx/5xx ≠ automatic status of every module span.**

Inspect each span individually and distinguish *technical faults*, *expected business conditions*, *caught exceptions*, and *HTTP responses*.

## 5. How Errors Appear Inside a Span Tree

### 5.1. Scenario A — Unhandled Error Propagating Across Multiple Modules

~~~text
HTTP POST /orders                    [ERROR, 520 ms]
└── orders.placeOrder               [ERROR or per instrumentation, 480 ms]
    └── payments.charge             [ERROR, 310 ms]
        └── HTTP payment gateway    [ERROR, 290 ms]
~~~

This illustrates an error **bubbling up** through synchronous calls. The innermost span reporting an error/exception is a sensible starting point for investigation, yet you still must examine the details inside: did the gateway return a real error, did the client time out due to a tight timeout, or did a connection failure occur?

**Do not assume "the parent of an `ERROR` span is always `ERROR` too."** Parent status depends on whether the exception crossed the instrumentation boundary, was caught and handled, and library conventions.

### 5.2. Scenario B — Child Fails While Parent Recovers

~~~text
HTTP POST /orders                      [UNSET/OK, HTTP 202]
└── orders.placeOrder                 [UNSET/OK]
    └── payments.charge               [ERROR]
~~~

`payments` throws an error; `orders` catches the exception, creates the order in a pending-payment state, and returns an accepted response. This can be valid business behavior if designed that way. In that case, **do not use the child's error to declare the overall request failed**.

### 5.3. Scenario C — Expected Business Rejection Without `ERROR`

For example, the payment gateway returns `DECLINED` normally; the application writes the declined state into the domain model and returns without throwing an exception. The `payments` span may show no error. That is not broken tracing: the technical operation succeeded even though **the business outcome was declined**.

To measure payment decline rates, use a dedicated **business metric** or structured log, such as a counter with a bounded `outcome` label. Do not use `span.status=ERROR` as an exact proxy for all business rejections.

### 5.4. Scenario D — Async Listener Fails After HTTP Completes

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as orders
    participant E as Event publication
    participant I as inventory listener
    C->>O: POST /orders
    O->>E: publish OrderPlaced
    O-->>C: HTTP 201
    E-->>I: process OrderPlaced (async)
    I--xI: IllegalStateException
    Note over I: Listener span may be ERROR<br/>on another branch or trace
~~~

HTTP 201 reflects the request outcome **at response time**. The listener error occurs **afterward** and does not automatically turn the HTTP server span into `ERROR`. Trace linkage between publisher and listener depends on **context propagation**, executors, transactions, and event timing.

Combine the **event publication registry, logs, and listener traces** to see whether the async task was retried or completed. The `module.events.published` counter only measures event publication, **not listener success**.

## 6. A Complete Numerical Example: Finding the Slow and Failing Step

Suppose a trace has these spans in relative time:

| Span | Start | End | Duration | Status |
| --- | ---: | ---: | ---: | --- |
| HTTP server `POST /orders` | 0 ms | 960 ms | 960 ms | `ERROR` |
| `orders.placeOrder` | 35 ms | 925 ms | 890 ms | `ERROR` |
| `payments.charge` | 110 ms | 850 ms | 740 ms | `ERROR` |
| HTTP client `POST /charge` | 160 ms | 820 ms | 660 ms | `ERROR` |

Logical analysis steps:

1. **Find operations ending in error:** identify which spans are `ERROR` and inspect exception events/HTTP status. If the HTTP client timed out, check whether the caller's timeout was triggered or the destination server returned an error.
2. **Compare durations down the tree:** `payments` accounts for 740 ms out of `orders`'s 890 ms; HTTP client accounts for 660 ms out of `payments`'s 740 ms.
3. **Compute non-child portion cautiously:** estimated self time of `orders` is roughly `890 − 740 = 150 ms`; `payments` is roughly `740 − 660 = 80 ms`, assuming each parent has exactly one instrumented synchronous child wholly within its interval.
4. **Identify the next investigation target:** 660 ms in the HTTP client is the largest instrumented wait segment. You still need status/timeout details, logs, and downstream service traces; duration alone cannot distinguish network trouble from server slowness.
5. **Do not sum nested durations:** total request time remains 960 ms, not `960 + 890 + 740 + 660`.

The ratio `740/890 ≈ 83%` tells you **most of `orders`'s time window overlapped with the `payments` operation** in this trace. You cannot claim `payments` consumed 83% CPU or is the root cause without deeper data.

### 6.1. What If a Span Is Long with No Children?

A 2-second `inventory.reserve` span showing no HTTP/DB children could stem from:

- Pure CPU work inside the module.
- Waiting on locks, schedulers, or uninstrumented I/O.
- Children lost due to sampling/filtering/exporter or partial trace rendering in the backend.
- Instrumentation not covering the inner operations.
- Span search filtering only specific spans so child spans were not loaded.

**Missing child spans are not proof of a CPU bottleneck.** Before optimizing code, inspect thread dumps, profiling, SQL timings, or targeted instrumentation.

### 6.2. One Trace Is Not Enough to Conclude a Trend

A 740 ms `payments.charge` span might be an outlier. To evaluate long-term performance, collect many samples for the same **module/method**, application version, and load conditions, then inspect `p50/p95/p99` distributions or an appropriate timer metric.

In a trace backend, p95 is computed over **collected and sampled spans**; understand sampling and representativeness before treating it as an all-request SLA/SLO. Dedicated latency metrics are usually better suited for aggregate dashboards and SLOs.

## 7. Lab: Enabling Tracing to Read Duration and Errors

To inspect module entry spans in a UI, you need **Spring Modulith observability instrumentation** and a compatible **tracer/exporter/backend**. The example below uses **Spring Boot 4.x with compatible Spring Modulith 2.x**, assuming dependency versions are managed via Spring Boot/Modulith BOMs. For other branches, check dependencies and properties for your exact version.

### 7.1. Illustrative Gradle Dependencies

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    // Spring Modulith: actuator + observability for module boundaries.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Spring Boot 4.x OpenTelemetry tracer / OTLP exporter.
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

`spring-modulith-starter-insight` includes Actuator support and Modulith observability. If you only need observability in a Spring Modulith 2.x branch providing the corresponding API, you can use `spring-modulith-observability-core` per official docs along with needed Boot dependencies.

Avoid adding two tracer implementations simultaneously without a clear reason. Spring Boot docs also cover Brave + Zipkin; this example picks OpenTelemetry + OTLP to align with a collector.

### 7.2. `application.yml` Configuration

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0

  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces

  endpoints:
    web:
      exposure:
        include: health,info,modulith
~~~

Notes:

- `probability: 1.0` ensures the lab captures traces reliably; production requires tuning sampling and data limits.
- The URL assumes an **OpenTelemetry collector/OTLP HTTP receiver** running at `localhost:4318`. In Docker, `localhost` resolves inside the **application container**, so you may need the service hostname on the shared network.
- Exposing `/actuator/modulith` lets you read module structure; this endpoint **is not a span history query API**. Use Tempo, Jaeger, Zipkin, or an equivalent backend to view traces.
- Even a 100% sampler does not guarantee the backend receives data if exporter/collector/network fails or the operation is not instrumented.

### 7.3. Sample Code with Two Modules and an Exception Path

**The `payments` module exposes a component in its API package:**

~~~java
// com/example/shop/payments/PaymentService.java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    public void charge(UUID orderId, BigDecimal amount) {
        // Simulated error condition for learning trace reading; not
        // complete payment transaction rules.
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must not be negative");
        }

        // Real payment gateway call omitted.
    }
}
~~~

**The `orders` module calls the `payments` component:**

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.payments.PaymentService;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentService paymentService;

    public OrderService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public UUID placeOrder(BigDecimal amount) {
        UUID orderId = UUID.randomUUID();
        paymentService.charge(orderId, amount);
        return orderId;
    }
}
~~~

**Controller triggering the path in an HTTP request:**

~~~java
// com/example/shop/web/OrderController.java
package com.example.shop.web;

import com.example.shop.orders.OrderService;
import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/orders")
    public Map<String, String> create(@RequestParam BigDecimal amount) {
        UUID id = orders.placeOrder(amount);
        return Map.of("orderId", id.toString());
    }
}
~~~

Assuming `ShopApplication` sits in `com.example.shop`, sub-packages are recognized as application modules by Spring Modulith. In a lab, exception handling and HTTP response mapping depend on configuration; this example omits `@ControllerAdvice` by default to keep the exception path clear.

Send two requests:

~~~bash
# Normal flow; goal is to inspect durations of orders and payments.
curl -i -X POST "http://localhost:8080/orders?amount=125.00"

# Trigger exception from payments; goal is to inspect span status.
curl -i -X POST "http://localhost:8080/orders?amount=-1.00"
~~~

**What to observe:**

1. Open each request's trace in the backend.
2. Locate spans with `module.identifier=orders` and `module.identifier=payments`.
3. Read start/end/duration and parent links of both module spans.
4. On the negative-amount request, check whether the `payments` span has `ERROR` or an exception event; then inspect the `orders` span and HTTP server span.
5. Record the **actual** observed values without assuming all three spans share identical status. Tracing backend, handlers, and versions dictate how errors render.

**Note:** In this example, the exception is intentional for testing instrumentation, not a production validation pattern. Real applications should validate inputs properly, avoid leaking sensitive details in exception messages, and classify business outcomes appropriately.

### 7.4. Recording Lab Results

| Field to record | Successful request | Exception request |
| --- | --- | --- |
| HTTP status | Measure yourself | Measure yourself |
| Trace ID | Measure yourself | Measure yourself |
| `orders` duration | Measure yourself | Measure yourself |
| `orders` span status | Measure yourself | Measure yourself |
| `payments` duration | Measure yourself | Measure yourself |
| `payments` span status | Measure yourself | Measure yourself |
| Exception event present? | Measure yourself | Measure yourself |
| Module span parent–child accurate? | Measure yourself | Measure yourself |

Compare durations **under the same config, same code branch**, and multiple runs rather than relying on a single measurement.

## 8. When Should You Create Custom Spans?

Module entry spans are designed to mark **module boundaries**; they do not cover every internal business step. If the `orders` span is long yet you cannot tell which part took time, add an **intentional observation** for an operation of interest.

Example of a service inside a module with a stock-reservation step worth observing:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class StockReservationService {

    private final ObservationRegistry registry;

    StockReservationService(ObservationRegistry registry) {
        this.registry = registry;
    }

    void reserve() {
        Observation observation =
                Observation.start("inventory.reserve-stock", registry);

        try (Observation.Scope scope = observation.openScope()) {
            doReserve();
        } catch (RuntimeException exception) {
            observation.error(exception);
            throw exception;
        } finally {
            observation.stop();
        }
    }

    private void doReserve() {
        // Real business logic.
    }
}
~~~

If Micrometer Tracing is configured and this code runs inside an active context, the observation can produce a detailed child span under the current operation. `observation.error(...)` records the error on the observation for handlers; whether exception events/status appear depends on the tracer bridge, instrumentation conventions, and exporter.

**Do not create spans for every helper method.** Add observations where operations carry distinct analytical value, such as calling a payment provider, reserving stock, or running a batch step. Keep observation names stable by operation type, never embedding order IDs or user IDs in names.

### 8.1. Never Attach Sensitive Labels

Avoid putting emails, access codes, tokens, payment card details, or personal data into span attributes or exception messages. Use `traceId` to correlate logs and enforce access/retention policies.

For metrics, only use bounded-cardinality tags such as `module.identifier` or `outcome`. Trace attributes can be richer, yet never an excuse to record secrets.

## 9. Checking Waterfall Data Reliability

A waterfall is only valuable when you understand possible data gaps or skew:

| Phenomenon | Why it affects reading duration/errors |
| --- | --- |
| Low sampling | Some traces are never sent; unrepresentative of every request |
| Exporter/collector failure | Traces missing spans, missing events, or absent altogether |
| Uninstrumented child operation | Parent looks long without inner breakdown |
| Incomplete trace loaded | May miss root/parent or spans from another service |
| Async thread lacks context propagation | Listener lands in another trace, breaking workflow continuity |
| Clock skew across processes | Timestamps may shift; compare cross-host ordering/durations carefully |
| Backend shows status only by color | May confuse official span status with UI heuristics |
| Exception caught inside method | Module entry span may see no escaping exception |
| HTTP status mapped by handler | HTTP status and module span status need not match |
| Multiple app versions live | Durations/exceptions across versions should not be mixed as equal conditions |

OpenTelemetry specifies timestamps are recorded on the clock of the process emitting the span; thus **do not treat cross-host timestamp differences as strict causal measurements when clock skew exists**. Parent links and span links remain useful for reconstructing relationships, yet cannot replace verifying actual execution context.

### 9.1. Can a Span Without `ERROR` Status Still Have an Exception?

Yes. Backends or instrumentation may record only partial signals, especially with custom code, error-recording policies, or truncated data. Inspect **status, events, attributes, and logs together**. Never conclude there was no error simply because the UI shows `UNSET`.

Conversely, `ERROR` does not mean the entire transaction had to roll back: a child operation might fail and be recovered via retry/fallback. To evaluate final business success, check business-layer outcomes.

### 9.2. When to Check Metric Error Rates Instead of Counting `ERROR` Spans?

If your goal is the 24-hour error rate, a **metric counter/timer with an appropriate `outcome` label** is usually more effective. Counting `ERROR` spans reflects only instrumented and sampled/exported traces, and a single failed request can emit multiple error spans.

In particular, `module.events.published` provided by Spring Modulith is an **event-publication counter**, not a **module error counter**. Never treat published event counts as error counts or completed listener counts. If you need per-module error rates, design dedicated metrics or observation timers alongside logs and business states.

## 10. Workflow for Reading a Slow or Failed Module Span

When a dashboard flags an anomalous module span, proceed in order:

1. **Establish scope:** which `module.identifier`, `module.method`, and `bean` vs. `event listener` does this span belong to? Does it share the `traceId` of the request under investigation?
2. **Inspect timing:** read start/end/duration and units (ms/s); compare span position on the waterfall against the HTTP server span and other module spans.
3. **Read parent–child links:** find the longest direct child and waiting segments inside the parent; avoid summing nested durations.
4. **Check errors:** examine `UNSET`/`ERROR`/`OK`, exception events, exception type, and statuses of any HTTP/DB client spans.
5. **Inspect code and context:** check whether exceptions are caught, whether fallbacks/retries exist, and whether external services, transactions, or async listeners are involved.
6. **Check trace completeness:** sampling, exporter, clock skew, context propagation, event/attribute limits, and backend queries.
7. **Cross-check independent data:** logs with trace ID, latency/error metrics, event registry, DB query timings, module graph, and Actuator.
8. **Reproduce under control:** reproduce slowness/errors in a lab and compare multiple traces or metric percentiles before optimizing.

Only after these steps should you attribute root cause to a specific module or dependency.

## 11. Common Reasoning Errors

| Misconception | Accurate understanding |
| --- | --- |
| "The `orders` span lasted 800 ms, so `orders` spent 800 ms of CPU." | Duration measures elapsed operation time; it can include I/O waits and child module time. |
| "Adding span durations equals total request time." | Spans nest and overlap, so never sum them directly. |
| "Parent automatically turns `ERROR` if child is `ERROR`." | Error status depends on instrumentation and whether the exception was caught. |
| "`UNSET` means guaranteed success." | `UNSET` is the default state with no explicit outcome assertion. |
| "An exception event guarantees HTTP returned 500." | Exceptions can be caught or mapped to another business/HTTP status. |
| "HTTP 200 proves the async listener succeeded." | Listeners can run after the response and fail in another branch/trace. |
| "A child taking 90% of parent time is the root cause." | It is the largest observed time segment; decompose further and verify root causes. |
| "No DB span means no database calls happened." | Could be missing instrumentation, sampling, exporter drop, or incomplete trace query. |
| "Counting error spans yields request failure rate." | One request can have multiple error spans and sampling biases; use proper metrics. |
| "The module graph shows durations and errors." | The graph shows static structure/dependencies; traces show observed runtime executions. |

## 12. Practice Exercises

### Exercise 1 — Computing Duration and Self Time

Given a trace with synchronous spans nested cleanly inside one another:

~~~text
HTTP request         0..800 ms
orders               40..750 ms
payments             120..620 ms
payment HTTP client  150..580 ms
~~~

Compute:

1. The duration of each span.
2. The **estimated** self time of `orders` and `payments` assuming no other children exist.
3. Why the sum of all span durations is not the request latency.

**Guided answer:** HTTP 800 ms, `orders` 710 ms, `payments` 500 ms, HTTP client 430 ms. Estimated self time of `orders` is 210 ms; `payments` is 70 ms. Total request time remains 800 ms because intervals nest.

### Exercise 2 — Two Children Running in Parallel

A parent span lasts 500 ms (`0..500 ms`); child A spans `50..350 ms`, and child B spans `150..450 ms`. Compute the union coverage of both children and the parent's estimated self time, assuming complete data.

**Guided answer:** Union of A and B is `50..450 ms` = 400 ms; estimated self time is 100 ms. Subtracting `300 + 300` directly is wrong.

### Exercise 3 — Child Fails Yet Request Succeeds

A trace shows `payments` with `ERROR`, `orders` with `UNSET`, and HTTP server returning `202 Accepted`. Propose **at least two** plausible explanations and two extra data sources to inspect.

**Hint:** `orders` may have caught the error and returned a pending status, or the error occurred in an attempt that later retried successfully. Inspect structured logs, retry/fallback flows, and business state.

### Exercise 4 — Asynchronous Listener

HTTP `POST /orders` finishes in 200 ms returning 201. Later, `inventory` runs for 600 ms and throws an exception. Explain:

1. Which duration represents the HTTP client's wait time?
2. Why might the listener appear in a different trace?
3. Where should you look to confirm whether the listener retried or remains incomplete?

**Hint:** HTTP latency is 200 ms; trace context needs propagation across async boundaries; the event publication registry/logs and listener trace reveal processing state.

### Exercise 5 — Investigating a Slow Module

In a lab, trigger two `orders → payments` calls—one normal and one where `payments` throws an exception. From the tracing backend, record duration, status, exception events, parent span ID, and HTTP status. Write a short paragraph explaining why a module span's status can differ from the HTTP span when `@ExceptionHandler` is added.

### Exercise 6 — Picking the Right Tool

Match each question with the right observability source:

| Question | Appropriate source |
| --- | --- |
| Which module depends on which module? | Module graph / `/actuator/modulith` |
| Which step was slow in one specific call? | Tracing / module spans |
| How much did median and p95 request latency rise? | Latency distribution metrics (or sampling-aware trace analytics) |
| How many times was `OrderPlaced` published? | Modulith event publication metrics |
| Did the async listener finish or is it retrying? | Event publication registry, logs, listener spans |
| Where did a specific exception occur in a request? | Error span + exception event + log correlation |

## 13. Self-Check Questions

1. Does a module span's `duration` measure CPU time or elapsed time?
2. A 300 ms child span sits inside a 500 ms parent. Should they be added into 800 ms?
3. When can you estimate self time as parent duration minus child duration?
4. Why must you not subtract the sum of durations of two parallel children?
5. How does `UNSET` differ from `OK`?
6. Are an exception event and span status `ERROR` the exact same field?
7. Why does a child `ERROR` not guarantee a parent `ERROR`?
8. Does HTTP 201 prove an asynchronous listener succeeded?
9. Why is the absence of a database span insufficient to conclude no database calls occurred?
10. Which metric type should accompany module spans to evaluate long-term latency?
11. Which two entry-point styles does `module.invocation-type` distinguish?
12. Why must you check context propagation when searching for an event listener's span?

## 14. Takeaways

**A module span's duration is the elapsed time of the operation at the module boundary**, potentially including child calls and wait times. Read durations via **waterfall and parent–child links**, without blindly summing nested intervals or equating elapsed time with CPU time.

**Span status describes errors of the instrumented operation**, not HTTP status or business outcome on its own. `UNSET` does not guarantee success; `ERROR` must be interpreted alongside exception events, logs, retries/fallbacks, and the span's position in the trace.

In Spring Modulith, the module graph and Actuator show **structure and dependencies**, event metrics show **publications**, and module spans show **how a runtime entry across a module boundary unfolded**. Only by combining these signals—especially across async and context propagation boundaries—can you draw well-grounded operational conclusions.

### References

- [Spring Modulith — Production-ready Features: Observing Application Modules and Module Entry Span](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Boot — Tracing: Micrometer Tracing, OpenTelemetry, sampling, correlation IDs](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Boot — Observability and context propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [OpenTelemetry — Trace API: time, span status, exception recording](https://opentelemetry.io/docs/specs/otel/trace/api/).
- [OpenTelemetry — Trace Data Model: duration, parent-child, partial traces, clock skew](https://opentelemetry.io/docs/specs/otel/trace/data-model/).
- [OpenTelemetry — Exceptions: events and attributes](https://opentelemetry.io/docs/specs/otel/trace/exceptions/).
