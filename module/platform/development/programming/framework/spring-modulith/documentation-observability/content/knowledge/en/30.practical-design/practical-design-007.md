# Designing Dashboards Around Business Flows

## Learning Objectives

A good dashboard for a **Spring Modulith** application must answer the business question: *"Which step has the order reached, where is it slowing down, and which part owns the failure?"* Simply placing CPU charts, request counts, and exception counts side by side makes it very hard for operations teams to tell when a multi-module flow is stuck.

The lesson **Designing Dashboards Around Business Flows** belongs to the **Practical Design** chapter within **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. It combines the **module graph**, architecture documentation, **Spring Boot Actuator**, **event metrics**, **distributed tracing**, and **context propagation** to observe a business workflow traversing multiple modules inside one Spring Boot application and potentially continuing across a message broker.

After completing this lesson, you will be able to:

1. Sketch a business flow and map each step to application modules, events, transactions, and external systems.
2. Distinguish business outcome metrics (business KPIs), operational indicators (SLIs), application event metrics, and message delivery status.
3. Design dashboards around key questions: **how many**, **how far**, **how long**, **where did it fail**, and **what is still pending**.
4. Build metrics with consistent names, units, and tags while avoiding excessive label cardinality.
5. Use traces/logs for deep investigation without assuming a single trace always survives every retry.
6. Set alerts and test dashboards against runtime evidence, while reconciling with documented module boundaries.

> **Example scope:** a commerce application with three modules—`orders`, `payments`, and `shipping`—optionally using Kafka to externalize part of its events. Metric names starting with `shop.flow.*` in this lesson are **application-defined metrics**, not default Spring Modulith metrics. Actuator, tracing, and metric export configurations must match your actual Spring Boot, Spring Modulith, and registry versions.

## 1. Start from the Business Flow, Not from Charts

Suppose a customer places an order. The expected workflow:

1. The **orders** module records a valid order, then publishes `OrderPlaced`.
2. The **payments** module receives the event and attempts to capture payment; on success it publishes `PaymentCaptured`, and on failure it records the appropriate outcome.
3. The **shipping** module receives `PaymentCaptured` and creates a shipment request.
4. When integrating with a shipping carrier, an integration event such as `ShipmentRequested` is **externalized** to a broker.
5. The system receives shipping confirmation and updates the business status to **shipment_ready**.

The dashboard's primary goal is to answer: *of the orders accepted, how many reached each milestone, how long did they wait, and which milestone produces the most failures?*

~~~mermaid
flowchart LR
    C["HTTP<br/>Place order"] --> O["orders<br/>order_accepted"]
    O -->|"OrderPlaced"| P["payments<br/>payment_captured"]
    P -->|"PaymentCaptured"| S["shipping<br/>shipment_requested"]
    S -->|"ShipmentRequested"| B[("Message broker")]
    B --> G["Shipping partner"]
    G -->|"Returns result"| R["shipping<br/>shipment_ready"]

    O -. "eventId / orderId" .-> M[("Metrics + logs")]
    P -. "eventId / orderId" .-> M
    S -. "eventId / orderId" .-> M
    R -. "eventId / orderId" .-> M
~~~

This diagram is a **logical flow**. It does not assert that all events execute in the same transaction or the same trace. In Spring Modulith, listeners using `@ApplicationModuleListener` typically execute post-commit, asynchronously, and in their own transaction. Once crossing to a broker, the flow leaves the process boundary. Every boundary affects how latency is measured and how telemetry correlates.

### 1.1. Business-to-Module Mapping Table

| Business Step | Owning Module / Component | Success Signal | What the Dashboard Must Reveal |
|---|---|---|---|
| Order acceptance | `orders` | `order_accepted` state persisted | Rejection rate, persistence errors, incoming order volume |
| Payment capture | `payments` | `payment_captured` state persisted | Payment failure rate, retries, processing duration |
| Shipment request | `shipping` | `shipment_requested` state persisted | Event backlog, broker send errors, post-payment lag |
| Partner receives request | Broker / external consumer | Broker acknowledgment or consumer confirmation, per contract | Producer failures, consumer lag, redelivered messages |
| Ready to ship | `shipping` | `shipment_ready` state persisted | Overdue orders, end-to-end duration, completion rate |

**Business outcome ownership** must be defined explicitly. For example, a broker acknowledging receipt of a message does **not** mean the carrier created a shipping label. Calling Kafka acknowledgment status "Shipment Succeeded" on a dashboard will mislead operators even when every technical metric is accurate.

### 1.2. The Module Graph Is the Map; Traces Are Actual Journeys

Spring Modulith analyzes application modules and generates documentation via `Documenter`; with Actuator support, `/actuator/modulith` can expose the modules the application recognizes at runtime.

Use the module graph to verify:

- Which module owns which public APIs and domain events.
- Whether dependencies among `orders`, `payments`, and `shipping` are valid.
- Whether a direct cross-module call is truly needed or should instead be an event.
- Which module names should appear in metrics and traces.

Use runtime telemetry to verify **whether a specific transaction actually walked through the described steps**. The graph does not prove an event was emitted; a trace dropped by sampling does not prove a module didn't run.

## 2. Choose Questions and KPIs Before Naming Metrics

Dashboards should flow from user questions to measurable data. A reference design:

| Question | Indicator | Preferred Data Source |
|---|---|---|
| How many orders were accepted in an hour? | `orders_accepted` | Durable state transitions or business counter |
| How many orders reached `shipment_ready`? | `shipments_ready` | Committed business state |
| How many orders are waiting on payment or shipping? | `pending_count` | Query over durable state or read model |
| How long has the oldest pending order been waiting? | `oldest_pending_seconds` | Timestamp of the pending state |
| Under what duration do 95% of payment attempts complete? | `payment_step_p95` | Micrometer Timer histogram per attempt |
| How many calls to the payment service failed? | `payment_attempt_failures` | Counter per **attempt**, tagged with error category |
| How many publications are waiting to be retried? | `publication_backlog` | Event Publication Registry if enabled |
| At which step did trace continuity break? | Traces/spans and correlated logs | Tracing backend, centralized logs |

**Two ratios commonly confused:**

- **Attempt success ratio:** successful calls / total attempts in the same time window. Measures technical component health and can be skewed by retries.
- **Cohort order completion rate:** orders from **the same accepted cohort** that reached the target state / total orders in that cohort. Measures business outcomes and requires correlating IDs and timestamps in durable storage.

Never divide `shipment_ready` over the last 5 minutes by `order_accepted` over the same 5 minutes and call it conversion rate, because completed orders may originate from earlier windows. In asynchronous pipelines, that calculation can exceed 100% or drop abruptly even when the system is healthy.

## 3. Standardize IDs and Observation Boundaries

Each event should carry a fixed **`eventId`**, an **`orderId`** to link business records, and **`occurredAt`** to establish when the event originated. When retrying the same event, keep the same `eventId`; even if processed successfully multiple times technically, business state updates must remain **idempotent**.

Different identifiers serve different purposes:

| Value | Purpose | Where Stored / Observed |
|---|---|---|
| `orderId` | Look up a specific order | Business database; controlled logs/traces |
| `eventId` | Deduplication, tracking an event across retries | Event payload, publication registry, logs |
| `correlationId` | Linking steps of a long-running workflow | Integration contract payloads/headers and logs |
| `traceId` | Linking spans of one or a group of executions | Tracing backend, configured MDC/logs |
| `module`, `step`, `outcome` | Grouping measurements | Bounded-value metric tags |

Putting **`orderId`/`eventId`/`traceId`** into Prometheus labels is a classic design mistake: each ID can create a new time series. Keep high-cardinality identifiers in logs, spans, or queryable stores; metrics should group by module name, step type, outcome, and error category with small value sets.

Never put full payment payloads, tokens, card numbers, or personally identifiable information into traces or logs. Drill-down queries must respect access controls and data retention policies.

## 4. Design a Measurement Model by Business Step

A custom convention can define the following metrics. Consistent naming makes filtering by module, outcome, and stage straightforward.

| Micrometer Meter | Type | Primary Tags | Meaning |
|---|---|---|---|
| `shop.flow.transition` | Counter | `flow`, `step`, `module`, `result` | Count of recorded **business state transitions** |
| `shop.flow.step.attempt` | Counter | `flow`, `step`, `module`, `outcome` | Execution attempts, including retries |
| `shop.flow.step.duration` | Timer | `flow`, `step`, `module` | Execution duration of one step attempt |
| `shop.flow.end.to.end` | Timer or durable-state measurement | `flow`, `outcome` | From order acceptance to completion milestone |
| `shop.flow.pending` | Gauge | `flow`, `step` | Count of items waiting at each step |
| `shop.flow.oldest.pending.age.seconds` | Gauge | `flow`, `step` | Age of oldest pending item, in seconds |
| `shop.flow.publication.pending` | Gauge if custom-implemented | `event_type`, `state` | Incomplete publications in the registry |

All meters prefixed with `shop.flow.*` are **proposed custom designs**. Spring Modulith provides its own metrics for application events, such as `module.events.published` in supported versions and observability setups. That internal publication metric does not replace `shop.flow.transition` and **does not prove a message reached the broker**.

### 4.1. Counters for State Transitions vs. Attempts

If 100 orders are accepted, 95 payments are captured, and 3 payment retries occur, the counts look like:

- `order_accepted`: 100 business transitions.
- `payment_captured`: 95 business transitions.
- `payment_capture`: 98 or more technical attempts, depending on failures/retries.

Using a single metric for both meanings causes double-counting. For business transitions, increment only when the state changes **exactly once** in data; for attempts, every outbound call to the payment gateway is a separate execution.

Metric counters remain in-memory telemetry exported/scraped periodically: crashes or disconnects can drop samples. When exact figures are needed for financial reconciliation, compute them from durable databases/ledgers, and use metrics for trends and alerting.

### 4.2. Execution Time vs. Waiting Time

Calling a payment gateway usually takes a few hundred milliseconds, whereas moving from `payment_captured` to `shipment_ready` can take minutes due to queues or partners.

Therefore, at least two views are needed:

1. **Step execution duration**: how long a handler actually runs. Use a Timer to measure and compute p50/p95/p99.
2. **Queue/waiting age and end-to-end latency**: derived from persisted business timestamps. This data remains meaningful across restarts and retries.

Never measure multi-hour wait times by keeping an HTTP span or transaction open. For asynchronous flows, rely on durable timestamps and correlation IDs.

## 5. Java Example: Creating Custom Metrics with Micrometer

Example using `MeterRegistry` and `enum` values so user-supplied IDs never generate arbitrary labels:

~~~java
package com.example.shop.observability;

import java.time.Duration;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    public enum FlowStep {
        ORDER_ACCEPTED("order_accepted", "orders"),
        PAYMENT_CAPTURE("payment_capture", "payments"),
        PAYMENT_CAPTURED("payment_captured", "payments"),
        SHIPMENT_REQUESTED("shipment_requested", "shipping"),
        SHIPMENT_READY("shipment_ready", "shipping");

        private final String id;
        private final String module;

        FlowStep(String id, String module) {
            this.id = id;
            this.module = module;
        }

        String id() { return id; }
        String module() { return module; }
    }

    private final MeterRegistry registry;

    public CheckoutMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    /** Record when a state transition succeeded. */
    public void transitionSucceeded(FlowStep step) {
        Counter.builder("shop.flow.transition")
            .description("Durable business transitions observed by this process")
            .tags("flow", "checkout",
                  "step", step.id(),
                  "module", step.module(),
                  "result", "success")
            .register(registry)
            .increment();
    }

    /** Record every execution attempt, including retries. */
    public void recordAttempt(
            FlowStep step, boolean success, Duration elapsed) {

        Counter.builder("shop.flow.step.attempt")
            .tags("flow", "checkout",
                  "step", step.id(),
                  "module", step.module(),
                  "outcome", success ? "success" : "failure")
            .register(registry)
            .increment();

        Timer.builder("shop.flow.step.duration")
            .description("Execution duration of one business step attempt")
            .publishPercentileHistogram()
            .tags("flow", "checkout",
                  "step", step.id(),
                  "module", step.module())
            .register(registry)
            .record(elapsed);
    }
}
~~~

This is **illustrative instrumentation code**, not a full application: you still need proper imports, public packages/APIs, and visibility rules for callers. If other modules need `CheckoutMetrics`, expose the measurement contract in a valid observable module or record telemetry inside each module per your module graph—never let instrumentation code create cyclic dependencies.

Example at the business layer:

~~~java
// Example assuming repository provides a conditional state transition.
// changed=true only when the record actually transitions to PAYMENT_CAPTURED.
boolean changed = orders.markPaymentCapturedIfPending(orderId);
if (changed) {
    checkoutMetrics.transitionSucceeded(CheckoutMetrics.FlowStep.PAYMENT_CAPTURED);
}
~~~

**Transaction note:** the snippet above illustrates recording upon the **state transition result**. If the method is inside a transaction that can roll back after incrementing the counter, metrics and database state can diverge. For strict accuracy, record after commit, emit from successful transaction completion, or compute KPIs directly from durable state. Even recording post-commit does not guarantee zero metric loss if the process crashes immediately after committing.

Agreeing on the recording rule matters more than sharing a class name. Clearly specify whether each metric reflects an **attempt** or a **committed state transition**, and test the effect of retries.

## 6. Configure Actuator, Prometheus, and Tracing

An illustrative Gradle Groovy DSL configuration showing relevant dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Versions should be managed by compatible Spring Boot/Spring Modulith BOMs. To ship traces to a backend, add a tracing bridge, exporter, and endpoint configuration matching your version; the Insight starter does not stand up a collector on its own.

Example strictly for a protected test environment:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  tracing:
    sampling:
      probability: 1.0
~~~

In production, expose only required endpoints and protect them via network policies and authentication/authorization. `/actuator/modulith` exists only if the Spring Modulith Actuator endpoint is actually registered; listing it in `include` does not create the endpoint by itself.

To verify once the application is running:

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/modulith
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
~~~

**Three distinct checks:**

- `/actuator/modulith`: discovered application module model.
- `/actuator/metrics`: meters registered at runtime.
- `/actuator/prometheus`: data exported in Prometheus format; requires the Prometheus registry and proper access permissions.

If you see application modules but no business metrics, trigger a workload that causes state transitions and verify `CheckoutMetrics` is actually invoked. If metrics appear without traces, check instrumentation, sampling, tracing bridge, exporter, and collector. Never treat HTTP 401/403 on an endpoint as proof that the application lacks Actuator.

## 7. Translate Metrics into Dashboard Queries

Assume Prometheus and Grafana are used. With Micrometer's Prometheus `MeterRegistry`, names like `shop.flow.*` are typically normalized to snake_case: counter `shop.flow.transition` appears as `shop_flow_transition_total`, and timer `shop.flow.step.duration` exports duration series with a `_seconds` suffix. Always **verify exact names on `/actuator/prometheus`**, as naming conventions and registry versions can vary.

The queries below are illustrative examples and must be adapted to your actual series.

### 7.1. Orders Accepted in One Hour

~~~promql
sum(
  increase(
    shop_flow_transition_total{
      flow="checkout",
      step="order_accepted",
      result="success"
    }[1h]
  )
)
~~~

This represents **metric-recorded transitions** within the window, not an exact accounting audit if processes restart or exporters drop data.

### 7.2. Failed Payment Attempts in Five Minutes

~~~promql
sum(
  increase(
    shop_flow_step_attempt_total{
      flow="checkout",
      step="payment_capture",
      outcome="failure"
    }[5m]
  )
)
~~~

On the same dashboard, add a panel for successful attempts so operators can tell a system that stopped calling the gateway apart from one calling it repeatedly with high failures.

### 7.3. Payment Gateway Failure Ratio per Attempt

~~~promql
sum(rate(shop_flow_step_attempt_total{
  flow="checkout", step="payment_capture", outcome="failure"
}[5m]))
/
clamp_min(
  sum(rate(shop_flow_step_attempt_total{
    flow="checkout", step="payment_capture"
  }[5m])),
  1e-9
)
~~~

This is an **attempt failure ratio**; if an order fails twice and succeeds on the third try, there are two failed attempts even though the order ultimately completes. Do not interpret this ratio as order conversion rate.

### 7.4. p95 Duration of a Payment Attempt

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      shop_flow_step_duration_seconds_bucket{
        flow="checkout",
        step="payment_capture"
      }[5m]
    )
  )
)
~~~

This query requires **histogram buckets** to be enabled, e.g., via `publishPercentileHistogram()` on the example Timer. If the registry does not export `_bucket` series, check actual histogram configuration rather than assuming zero requests occurred. The p95 in this query is in **seconds** and measures one attempt, not the total time from order receipt to completion.

### 7.5. Backlog per Step and Oldest Pending Order Age

If the application exposes gauges backed by a database/read model, you can query:

~~~promql
sum by (step) (
  shop_flow_pending{flow="checkout"}
)
~~~

~~~promql
max by (step) (
  shop_flow_oldest_pending_age_seconds{flow="checkout"}
)
~~~

These two names are illustrative Prometheus names for application-provided gauges. If state lives in **one shared database** queried by multiple replicas, do not `sum` a system-wide gauge duplicated across every replica, or you will double-count. Either emit from a single elected source or aggregate according to the gauge's true semantics.

A rising backlog with steady attempt rates suggests processing capacity is below inflow; a rising backlog alongside rising externalization failures points to a broker issue; a large backlog solely at `shipment_ready` points to a slow shipping partner.

## 8. Journey-Oriented Dashboard Layout

A dashboard should offer layered views, from business outcomes down to technical bottlenecks.

### 8.1. Layer 1 — Overall Health

At the top of the page, place panels readable in seconds:

| Panel | Question | How to Present |
|---|---|---|
| Orders accepted | What is workflow inflow? | Single stat + hourly trend |
| Cohort completion | How far have recent orders progressed? | Ratio from durable state, lagged by cohort age |
| Pending orders | How many orders need follow-up processing? | Stat + breakdown by step |
| Oldest pending order | Are any orders past acceptable wait time? | Max age + expected threshold |
| Current processing errors | Are payments/shipping failing heavily? | Attempt failure ratio |
| End-to-end latency | How long do customers actually wait? | p50/p95 from business timestamps |

Do not cram every panel onto one screen. Use a 5-minute window for near-real-time status and a 24-hour window for trends; for cohort conversion, explicitly state **when the cohort started** and distinguish orders that have not yet had enough time to finish.

### 8.2. Layer 2 — Time-Aware Funnel

Example data for a cohort received within one hour:

| Milestone | Orders in Same Cohort | Interpretation |
|---|---:|---|
| `order_accepted` | 1,000 | Initial cohort |
| `payment_captured` | 940 | 60 not yet captured or declined |
| `shipment_requested` | 925 | 15 paid but shipment not yet requested |
| `shipment_ready` | 900 | 25 requested and awaiting carrier confirmation |

Numbers in the table are **illustrative assumptions**, not live project data. If a cohort is young, a low `shipment_ready` count may simply reflect **orders within normal waiting time**. Split each milestone into *pending within SLO* and *pending overdue*.

Funnels highlight where drop-off occurs; traces and logs diagnose **why**. Funnels should not replace the official business state machine, especially when refunds, cancellations, or failed deliveries exist.

### 8.3. Layer 3 — Timing, Retries, and Publications

Group panels by module or business capability instead of mixing metrics with incompatible units:

- **Payments:** attempt throughput, error ratio, p95 gateway duration, overdue pending payments.
- **Shipping:** `PaymentCaptured` events received, `ShipmentRequested` count, backlog, redelivery count, and lag to `shipment_ready`.
- **Broker/externalization:** publish acknowledgments, failure rate, consumer lag, and pending/failed publications if using the Event Publication Registry.
- **Trace quality:** whether spans cross module boundaries, where traces lose context, and whether exporters succeed.

Never merge **application events published**, **Kafka records published**, and **consumer processing completed** into a single "event success" metric. Those three figures reflect different points in time and different guarantees.

### 8.4. Layer 4 — Drill-Down to Specific Transactions

When a panel signals an issue, on-call responders must be able to click or filter using authorized fields to reach:

1. Lists of overdue or failed orders in the time window.
2. Centralized logs filtered by controlled `orderId`, `eventId`, or `correlationId`.
3. A trace showing the HTTP request, module entry, and corresponding handler spans.
4. Broker message state and publication registry state if externalization is involved.
5. Recovery actions: controlled retries, compensation, or manual support per runbook.

A dashboard showing only total error counts without links to specific events loses most of its incident-response value.

## 9. Connect the Module Graph to Observability

Spring Modulith's structure works naturally as an incident-localization map:

~~~mermaid
flowchart TB
    subgraph Static["Architectural Evidence"]
        SRC["ApplicationModules + Documenter"]
        ACT["Actuator /actuator/modulith"]
    end
    subgraph Runtime["Runtime Evidence"]
        EVT["Application event metrics"]
        BIZ["Custom business metrics"]
        TR["Spans + structured logs"]
        REG["Publication registry / broker state"]
    end
    SRC --> MAP["Module + business flow map"]
    ACT --> MAP
    EVT --> BOARD["Dashboards / alerts"]
    BIZ --> BOARD
    TR --> BOARD
    REG --> BOARD
    MAP -. "reconcile modules, events, and owners" .-> BOARD
~~~

In practice, store a **baseline module graph** (generated from the deployed version) and diff it on every architectural change. If a direct dependency is added from `shipping` into `payments` internals, the dashboard can still look "green" even though module boundaries were broken. `ApplicationModules.verify()` tests and module graph documentation catch architectural issues that runtime metrics do not cover.

With the Insight starter and matching observability setup, traces can carry module-entry attributes. Exact span names and attribute keys depend on version; inspect real spans before hardcoding filters for `module.identifier`, `module.name`, or `module.method`. Metrics/traces tell you **whether a flow ran**; the module graph tells you **whether the flow matches the design**.

### 9.1. Trace Boundaries During Asynchronous Execution

Suppose `orders` emits an event inside transaction T1, and the `payments` listener runs post-commit on another executor:

- Once T1 commits, a listener failure does not automatically roll back T1.
- The current span is thread-bound context; if the executor does not propagate it, the listener can start a separate trace.
- Context propagation can use a task decorator or mechanisms supported by your Spring Boot/Framework version; test the actual executor.
- When events externalize over Kafka, producer and consumer need compatible observation and trace header injection/extraction.
- When a publication is replayed after restart, the original request's trace may already be closed; starting a new trace is valid.

Therefore, use **`eventId` and `correlationId`** to connect business executions across time. `traceId` serves per-execution analysis, not as the sole identifier for the entire multi-hour workflow.

## 10. Define Meaningful SLIs, SLOs, and Alerts

An **SLI (Service Level Indicator)** is a measurable quantity. An **SLO (Service Level Objective)** is the target for that quantity over a time window. Example:

| SLI | Illustrative SLO | Source |
|---|---|---|
| Payment attempt success rate | ≥ 99% over 30 minutes, for system errors | `shop.flow.step.attempt` with error classification |
| p95 payment attempt duration | Under 2 seconds over 15 minutes | Timer histogram |
| Overdue orders waiting for shipping | 0 orders over 15 minutes in test env | Durable pending state |
| Age of publications awaiting retry | Under 5 minutes | Event Publication Registry |
| Cohort completion rate | ≥ 98% after 1 day | Cohort query from database/read model |

Thresholds in the table are **assumptions for learning design**, not mandatory Spring Modulith standards. In production, base them on business requirements, seasonal traffic, partner schedules, and delayed data arrival.

For the payment gateway, separate technical errors (`timeout`, `connection_error`) from valid payment rejections (`declined`). Mixing them causes false alerts when customers enter invalid card details.

**Alert organization tip:** prioritize alerts based on customer-impacting outcomes (overdue orders) plus a few early indicators (gateway error ratio, publication backlog), linking technical panels for investigation. Avoid one alert per meter, or a broker outage will trigger dozens of simultaneous pages.

### 10.1. Example Alert on Pending Age

With `shop_flow_oldest_pending_age_seconds` exported with clean semantics, a hypothetical expression:

~~~promql
max(
  shop_flow_oldest_pending_age_seconds{
    flow="checkout",
    step="shipping"
  }
) > 900
~~~

This corresponds to **maximum wait age exceeding 15 minutes**. In alert rules, combine `for:` clauses and minimum traffic guards to reduce noise. If the gauge stops reporting, the expression may return no series; create a separate alert for scrape/telemetry loss rather than treating "no data" as "zero pending."

## 11. Dashboard Verification Scenarios

Testing a dashboard requires both **data accuracy** and **investigative usability**. Before testing, prepare test orders with explicit timestamps, a tracing backend/metric registry, and a message broker if the flow uses externalization.

| Code | Action | Expected Verification |
|---|---|---|
| D1 | One order completes all steps without errors | All four milestones show correct states; matching metrics appear; end-to-end duration is determined |
| D2 | Payment times out once then succeeds on retry | Attempt counter increments for failure and success; business `payment_captured` records only one transition |
| D3 | Order is validly declined for payment | Dashboard classifies as business rejection, not default infra error |
| D4 | `orders` transaction rolls back | No committed `order_accepted` or post-commit message appears |
| D5 | Broker temporarily unreachable | Pending/failed publications and producer errors are investigable; shipment is not marked complete |
| D6 | Broker recovers and redelivers same `eventId` | Consumer is idempotent; dashboard does not double-count business transitions |
| D7 | Async listener runs without context propagation | Traces may split; logs still correlate via `eventId`/`correlationId` |
| D8 | Enable propagation and instrument broker | Verify trace/span linkage with real messages, not just config review |
| D9 | Restart app, then replay pending publication | New trace created, yet event/correlation ID still links investigation; pending drops on completion |
| D10 | Violate module boundaries in code | `ApplicationModules.verify()` or architecture check catches it; runtime dashboard is not treated as a substitute |
| D11 | Create 100 orders in one cohort including delayed ones | Cohort funnel and overdue metrics reflect that exact group without mixing other windows |
| D12 | Disable metric scraping or collector | Dashboard displays missing data / unknown rather than 0 errors or 100% success |

For Prometheus dashboards, verify actual series names, labels, units, counter/gauge types, and scrape intervals. Queries can remain syntactically valid while returning wrong semantics if metrics were renamed or duplicated across replicas.

### 11.1. How to Validate a Successful Case

When a test order finishes, gather **four types of evidence**:

1. **Durable state:** order accepted, payment captured, and shipment ready exactly once.
2. **Application telemetry:** business counters/timers recorded; Modulith event metrics reflect event publication where instrumentation is enabled.
3. **Tracing/logs:** main modules/handlers, latencies, and thread/broker links are visible.
4. **Module architecture:** inter-module dependencies match the architecture graph and structural tests.

Looking only at a "green" dashboard while ignoring durable state can hide duplicate deliveries, excessive retries, and inaccurate conversion reporting.

## 12. Real Incident Investigation Walkthrough

Over the last 30 minutes, the dashboard reports:

- `order_accepted` is steady.
- `payment_capture` has low p95 and nearly unchanged failure ratio.
- `shipment_requested` keeps climbing.
- `shipment_ready` grows slowly and `oldest_pending_age_seconds` crosses its threshold.
- Kafka producer errors are 0, while consumer lag is rising.

Logical investigation sequence:

1. Isolate the bottleneck **after shipment was requested**; avoid blaming `orders` just because customers see delayed order status.
2. Inspect the publication registry to confirm whether the publisher delivered events cleanly or still needs resubmission.
3. Check consumer lag, error logs, `eventId`s, and consumer/partner retry or duplicate behavior.
4. Open traces of recent executions; when original traces are unavailable due to async retries, use `correlationId` and durable timestamps.
5. Check overdue pending items by cohort/order, then execute remediation to drain backlog, handle poison messages, or recover consumers.
6. After remediation, verify pending counts drop, end-to-end latency recovers, and business state updates—not merely that Kafka lag returned to 0.

This walkthrough demonstrates how a flow-oriented dashboard guides operators from **customer order impact** to **a concrete technical boundary** by combining metrics, traces, registries, and durable state.

## 13. Design Checklist and Applied Exercise

Before publishing the dashboard, check:

- Are owners and the exact meaning of "success" defined for every business milestone?
- Are `attempt`, business transition, application event publication, and broker acknowledgment kept distinct?
- Is cohort conversion distinguished from fixed-window processing ratios?
- Do metrics have clear units, bounded tags, and correct aggregation across multiple replicas?
- Are pending/oldest-age panels included to catch cases where *the next step never happens*?
- Do valid correlation IDs link to logs/traces, including post-restart retries?
- Are module boundaries verified via graphs and architecture tests in addition to runtime telemetry?
- Do alerts reflect customer impact and SLO targets?
- Are Actuator endpoints, metric exporters, and diagnostic logs access-controlled?

**Exercise:** Build a dashboard for the `orders → payments → shipping` workflow from a Spring Modulith application. Implement business metrics following Section 4, add an Actuator/architecture panel referencing the module graph, a cohort-aware funnel, attempt failure panels, p95, and pending age. Then run three scenarios: **success**, **payment retry**, and **slow broker/consumer**. For each scenario, collect evidence from the database, Actuator/Prometheus, traces, and logs; explain what each panel measures, its unit, and why it pinpoints the bottleneck.

**Acceptance deliverables:** a screenshot or dashboard configuration, KPI/SLI/SLO definition table, module graph, queries verified against real series names, and three anonymized investigation logs carrying correlation IDs. Conclusions must rely on durable business state and runtime evidence, not merely on having observability dependencies on the classpath.

## References

- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating boundary documentation and application diagrams.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, module observability, and event metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, event publication registry, and externalization.
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and access control.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): metrics, tracing, and context propagation.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): Counter, Timer, Gauge, tags, and registries.
- [Prometheus — Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/): choosing windows, `rate`, `increase`, and labels.
