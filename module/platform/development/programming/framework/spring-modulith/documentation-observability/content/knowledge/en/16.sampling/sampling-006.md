# Keeping Error Traces Despite Low Sampling Rates

## 1. The Problem: Normal Traces Are Abundant, Error Traces Are Rare

In a Spring Boot application using **Spring Modulith**, a single request can pass through multiple application modules. For example, the **ordering** module calls **payment**, publishes an **OrderPlaced** event, and then the **notification** module handles the notification. Spring Modulith can create module-entry observations at instrumented API entry points; Micrometer Tracing translates those observations into spans searchable in a tracing backend.

As traffic grows, collecting 100% of traces can consume excessive bandwidth, CPU, memory, storage costs, and query time. Consequently, systems commonly lower the sampling rate—say, keeping only 5% of traces. Yet if a very rare request fails, it may fall into the 95% that were dropped. When the operations team needs to investigate most urgently, the trace is missing.

The requirement **"keep error traces despite a low sampling rate"** must satisfy two goals:

- Retain traces carrying important signals such as span status **ERROR**, exceptions, or durations exceeding a threshold.
- Capture only a small fraction of normal traces to control costs.

The appropriate solution for this scenario is **tail-based sampling**: collect the trace's spans first, wait for sufficient information, and then decide whether to export the trace. The Collector can retain every trace with errors and only a subset of error-free traces.

A critical rule right from the start: if the application already **head-sampled 5% and dropped 95% before sending to the collector**, the tail sampler cannot recover the dropped traces. For tail sampling to pick up errors, candidate spans must reach the tail-sampling collector. In the straightforward model, the application sends 100% of traces to the collector; the collector then keeps all error traces plus a baseline percentage of normal traces.

This lesson belongs to the **Sampling** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module uses Spring Modulith to document application module boundaries and observe runtime interactions through the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish head-based sampling and tail-based sampling.
2. Explain why low-probability head sampling cannot reliably retain errors occurring later.
3. Configure a Spring Boot application to send traces to an OpenTelemetry Collector for tail sampling.
4. Keep traces with span status ERROR, slow traces, and a baseline ratio of normal traces.
5. Understand the roles of decision_wait, in-memory trace limits, and trace-ID routing.
6. Ensure errors are properly recorded on spans, even when exceptions are handled or retried.
7. Distinguish trace sampling from event metrics, Event Publication Registry, and message-processing reliability.
8. Verify sampling effectiveness and troubleshoot missing-trace cases.

## 2. How Do Head-Based and Tail-Based Sampling Differ?

### 2.1. Head-Based Sampling: Deciding at the Start of the Trace

**Head-based sampling** decides whether to capture a trace right when the trace begins, usually at the initial server or SDK. The decision is made before knowing whether the overall processing will fail.

For example, with a 5% sampling probability:

~~~text
Request starts
    |
    +-- Sampler decides 5%? ------- No ---> Do not export trace
    |                                  (later spans cannot rescue trace)
    |
    +-- Yes -----------------------> Record/export trace spans
                                      |
                                      +-- May succeed
                                      +-- May fail
~~~

Head sampling's advantages are early decisions, minimal trace buffering in memory, and immediate data reduction at the application. Its drawback is that the sampler cannot know an error will occur near the end of the request, inside a deeper module, or inside an async listener.

With parent-based sampling, child spans generally inherit the parent's sampling decision. If the root trace was already dropped, downstream services normally cannot reconstruct a full trace on their own merely by enabling an independent sampler.

### 2.2. Tail-Based Sampling: Deciding After Seeing the Trace

**Tail-based sampling** receives a trace's spans, temporarily buffers them in the collector, waits for a window to gather sufficient data, and then applies policies:

~~~mermaid
flowchart LR
    A["App sends candidate spans"]
    B["Collector receives and groups by trace ID"]
    C["Hold trace temporarily in memory"]
    D["Wait for decision_wait"]
    E{"Is trace error or slow?"}
    F["Keep trace"]
    G{"Selected for baseline?"}
    H["Keep normal trace"]
    I["Drop trace from export"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F
    E -->|"No"| G
    G -->|"Yes"| H
    G -->|"No"| I
~~~

Because the decision occurs after spans finish, the collector can inspect trace status, duration, and attributes. This makes it possible to prioritize error traces even when they are rare.

### 2.3. Comparison

| Criterion | Head-based sampling | Tail-based sampling |
| --- | --- | --- |
| Decision timing | When the trace starts. | After the collector receives enough data within the wait window. |
| Knows final errors? | Typically unknown. | Can inspect received statuses/attributes. |
| Keeps all error traces | Not guaranteed if the sampler dropped early. | Can configure policies to keep error traces, provided all needed spans reach the collector. |
| Where are resources spent? | Mainly reduces load at the app and downstream. | Collector needs memory, CPU, and bandwidth to hold candidate traces. |
| Decision latency | Low. | Has latency from buffering and decision_wait. |
| Scalability | Relatively simple. | Requires capacity planning and consistent trace routing. |
| Best suited for | Very high traffic needing simple sampling. | Needing to prioritize errors, slow traces, or post-processing attributes. |

## 3. Critical Rule: Do Not Drop Traces Before the Tail Sampler

Suppose an application sets a head sampling probability of 5% and then exports spans to an OpenTelemetry Collector with a tail-sampling processor:

~~~text
Application:
  100% of requests start
      |
      +-- Head sampler keeps 5% --------> Collector
      |
      +-- Head sampler drops 95% -------> No data reaches Collector

Collector:
  Only sees the 5% kept by the application
  -> Cannot know which traces in the remaining 95% failed
~~~

This configuration **fails to meet the requirement of keeping every error trace**. A tail sampler can only evaluate traces it actually receives.

In the full tail-sampling model, the application sends all candidate traces to the collector:

~~~text
Application:
  Head sampling = 100%
      |
      +-- Export all candidate spans
              |
              v
OpenTelemetry Collector:
  Keep all traces with ERROR
  Keep slow traces per threshold
  Keep 5% of normal traces
  Drop the rest
              |
              v
Tracing backend:
  Only receives traces passing policies
~~~

**100% on the application side does not mean the backend stores 100% of traces.** It means the collector receives the data needed to make tail-based decisions. The backend only receives traces selected by policy.

In return, the collector still has to receive and process all candidate spans. Tail sampling reduces trace storage in the backend, but does not eliminate network and ingestion costs into the collector. You must deploy a collector provisioned to handle that load.

## 4. Architecture: Spring Boot + Spring Modulith + OpenTelemetry Collector

A practical pipeline may consist of:

~~~mermaid
flowchart TB
    subgraph App["Spring Boot application"]
        HTTP["HTTP instrumentation"]
        MOD["Spring Modulith module-entry observations"]
        EVENT["Event listener / business observations"]
        REG["ObservationRegistry"]
        TRACE["Micrometer Tracing + OTel bridge"]
        HTTP --> REG
        MOD --> REG
        EVENT --> REG
        REG --> TRACE
    end
    SDK["OTLP exporter"]
    COL["OpenTelemetry Collector Contrib<br/>tail_sampling processor"]
    BACK["Tempo / Jaeger / tracing backend"]
    TRACE --> SDK --> COL --> BACK
~~~

### 4.1. Role of Each Component

| Component | Responsibility |
| --- | --- |
| Spring Boot instrumentation | Creates observations for HTTP, clients, databases, or supported components. |
| Spring Modulith Insight/observability | Creates module-entry observations and event metrics for application modules. |
| ObservationRegistry | Coordinates observation lifecycles and handlers. |
| Micrometer Tracing OTel bridge | Translates Micrometer Tracing API calls to OpenTelemetry. |
| OTLP exporter | Sends spans from the application to the collector. |
| OpenTelemetry Collector Contrib | Groups spans by trace, applies tail-sampling policies, and exports retained traces. |
| Tempo/Jaeger or other backend | Stores and enables querying of traces forwarded by the collector. |

The Spring Modulith Insight Starter provides module observability/Actuator support. It **does not make tail-sampling decisions** and does not replace the exporter or collector.

### 4.2. Illustrative Gradle Dependencies

For a Spring Boot 3.x project with compatible dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Micrometer Tracing API bridged to OpenTelemetry.
    implementation("io.micrometer:micrometer-tracing-bridge-otel")

    // Export spans via OTLP.
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    // Spring Modulith instrumentation.
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

Artifact versions should be managed via compatible Spring Boot/Spring Modulith BOMs. In newer Spring Boot generations, the OpenTelemetry starter or auto-configuration may differ; use dependencies and documentation matching your exact version rather than mixing snippets across generations.

If an application uses only the Brave bridge and Zipkin reporter, you cannot apply this exact OTLP collector configuration without adding a compatible ingestion path. This hands-on lesson focuses on **Micrometer Tracing + OpenTelemetry bridge + OTLP** to leverage OpenTelemetry Collector Contrib's tail_sampling.

## 5. Configuring the Application to Send All Candidate Traces to the Collector

### 5.1. Configuring Sampling Probability in Spring Boot

Example application.yml:

~~~yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

In the corresponding Spring Boot configuration:

- management.tracing.sampling.probability: 1.0 instructs the application-side sampler to sample every root trace so the collector receives full candidate traces.
- management.otlp.tracing.endpoint points to the collector's OTLP/HTTP receiver. Verify exact property names and endpoint defaults for your Spring Boot version.
- spring.application.name identifies the service in telemetry; do not use dynamic per-request names.

If the system uses OTLP/gRPC instead of OTLP/HTTP, the endpoint/port and exporter configuration will differ. The Collector in the next example accepts both gRPC and HTTP.

**Important:** all services that can emit spans in a trace must share a consistent head-sampling policy. If the first service sends sampled=0, a downstream service using a parent-based sampler may skip exporting spans, leaving the tail sampler with only part of the trace. To retain cross-service errors via tail sampling, ensure upstream spans are also sent to the collector.

### 5.2. Sampling Probability is Not the Final Storage Rate

In the example above, 1.0 means **the application's head sampler does not drop traces probabilistically**. The collector can still drop normal traces after evaluating policies. The final storage rate depends on:

- The error trace rate.
- The rate of traces exceeding latency thresholds.
- The selected baseline percentage.
- Other policies and how they combine.

If 2% of traces fail, 1% are slow without errors, and baseline selects 5% of normal traces, the final export rate is not necessarily 5%. It also depends on whether those groups overlap.

## 6. Configuring Tail Sampling in OpenTelemetry Collector Contrib

tail_sampling is a processor included in the **OpenTelemetry Collector Contrib** distribution. Use a Collector distribution containing this processor; a minimal core Collector binary may omit it.

### 6.1. Sample Pipeline: Keep Errors, Keep Slow Traces, and Take a 5% Baseline

Example collector configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

      - name: baseline-non-error
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:

exporters:
  otlp:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

This is an **illustrative configuration for a development environment**. Tune limit_mib, spike_limit_mib, num_traces, expected throughput, endpoints, TLS, and authentication for your Collector version and real load. Never use insecure: true for production connections over untrusted networks.

### 6.2. Policies in the Example

| Policy | Condition | Action |
| --- | --- | --- |
| keep-errors | Trace contains a span with status ERROR. | Keep trace. |
| keep-slow-traces | Trace duration reaches 1,000 ms threshold. | Keep trace. |
| baseline-non-error | Trace selected with 5% probability. | Keep a baseline sample to observe normal behavior. |

Policies in the list follow OR-like inclusion logic: **matching a single policy is enough to keep the trace**. Thus error or slow traces are prioritized, while remaining traces still have a chance to enter the baseline. A trace that is both errored and slow is still exported only once—not duplicated just because it matched two policies.

If the goal is **keeping errors only with no baseline**, you can remove the probabilistic policy. However, tracing dashboards will then lack examples of healthy flows, making it harder to compare normal behavior against failures.

### 6.3. Meaning of Key Parameters

| Parameter | Meaning | How to choose |
| --- | --- | --- |
| decision_wait | How long the processor waits for additional spans before deciding. | Must be long enough for key spans—especially consumer/event spans—to arrive at the collector. |
| num_traces | Maximum number of traces held in memory for evaluation. | Estimate from new traces/sec and wait duration. |
| expected_new_traces_per_sec | Estimated rate of new traces so the processor prepares capacity. | Set near peak traffic; monitor memory and drops. |
| threshold_ms | Policy latency threshold. | Choose according to SLO/SLI and actual distributions. |
| sampling_percentage | Baseline percentage for the probabilistic policy. | Balance investigation capability against storage cost. |

Too short a decision_wait can cause the collector to decide before listener or downstream error spans arrive. Too long increases memory retention time and delays trace appearance. Too low a num_traces relative to traffic can cause pressure or incomplete evaluations.

### 6.4. Not a Universal Production Config for All Workloads

Numbers like 50,000 traces, 15s, and 1,000 traces/s are illustrative starting values only. Measure:

- New traces per second and average spans per trace.
- Trace duration and message consumer delays.
- Span size, attribute/event counts, and baggage.
- Collector RAM, traces awaiting decision, and dropped trace counts.
- Delay from request completion until traces appear in the backend.

Base capacity on real metrics and load-test before running in production.

## 7. Conditions for Error Policies to Actually Recognize Errors

The tail sampler does not automatically understand every log line containing the word ERROR. The status_code policy checks **span status**. Therefore, instrumentation must record errors accurately on the corresponding span.

### 7.1. Exceptions Must Be Recorded

In many Spring Boot instrumentations, error HTTP statuses or unhandled exceptions are recorded automatically. For custom observations, if the callback throws an exception without swallowing it, the Observation API can record the error in its lifecycle; the tracing handler then maps it to the span.

Example using the Observation API:

~~~java
package com.example.shop.payment;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class PaymentCaptureService {

    private final ObservationRegistry registry;
    private final PaymentGateway gateway;

    PaymentCaptureService(
            ObservationRegistry registry,
            PaymentGateway gateway) {
        this.registry = registry;
        this.gateway = gateway;
    }

    void capture(String orderId) {
        Observation.createNotStarted("payment.capture", registry)
            .contextualName("capture payment")
            .observe(() -> gateway.capture(orderId));
    }
}
~~~

PaymentGateway is an illustrative interface. If gateway.capture(...) throws an exception, the exception passes through the callback and the observation can record the error. If code catches the exception and returns normally, do not assume the span still carries status ERROR.

### 7.2. Internally Handled Errors Must Be Explicitly Marked

If the application intentionally catches and handles an exception while still wanting to retain the trace for debugging, it must explicitly record the error status or an attribute/marker that a policy can inspect. The exact mechanism depends on the instrumentation API in use. With a Micrometer Tracing Span directly, errors can be recorded via Span.error(ex); with Observation, use its lifecycle/error API or a convention/handler matching your version.

Do not mechanically turn every rejected business outcome into ERROR. For instance, a user entering an invalid promo code may be an expected business outcome, whereas a database timeout or unavailable payment gateway is a technical failure worth prioritizing. Clearly define what counts as an operational error.

### 7.3. HTTP Status Does Not Always Reflect Business Errors

A request may return HTTP 200 while carrying a business failure inside its payload; conversely, HTTP 4xx may be an expected client error. If tail policies rely solely on span status, ensure instrumentation or conventions map semantics appropriately.

You can add attributes/markers for policies when finer distinction is needed:

- error.type or span status by convention.
- A stable attribute such as business.outcome=declined if you want to retain traces for a specific business category.
- A latency threshold to retain slow traces even without exceptions.

Attributes used for tail sampling should follow clear conventions and contain no sensitive data.

## 8. Spring Modulith: Keeping Error Traces at Module and Event Boundaries

### 8.1. Module-Entry Spans Pinpoint Which Module Failed

Spring Modulith can create module-entry observations when calls enter instrumented module APIs. Tags such as:

- module.identifier
- module.name
- module.method
- module.invocation-type

help the tracing backend distinguish entry points for ordering, payment, or notification. When a module span is marked ERROR, the tail sampler can retain the trace containing that span even if the original request did not fail at the HTTP layer.

The module graph from /actuator/modulith remains static architectural data; traces are evidence of an instrumented runtime execution. Both complement each other when investigating cross-module errors.

### 8.2. Asynchronous Event Listeners

Suppose ordering publishes OrderPlaced and notification processes it via @ApplicationModuleListener:

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        emailGateway.sendConfirmation(event.orderId());
    }
}
~~~

@ApplicationModuleListener supports post-commit, asynchronous execution in a dedicated transaction per Spring Modulith semantics. If the listener runs on another executor thread, **context propagation** is required for trace context to follow the task. For custom executors, you can attach a ContextPropagatingTaskDecorator to the appropriate executor.

The tail sampler can only group spans into the same trace if they truly share the **same trace ID** and are routed to the same tail-sampling processor. If the listener starts an independent trace due to lost context, the policy can still retain the listener trace if it carries ERROR status, but it will no longer form a continuous trace with the original request.

### 8.3. Retries After Commit or Restart

The Event Publication Registry tracks publications to transactional listeners and can support resubmitting incomplete publications per configuration. If a retry happens after a process restart, the original trace may have ended long ago. In that case:

- The retry's trace may be a new trace.
- The tail sampler evaluates the new trace by its own status/latency/attributes.
- Business correlation IDs help link retry attempts belonging to the same order.
- Do not use correlation IDs as trace IDs or fabricate stale parent spans when context is no longer valid.

**Keeping error traces** and **ensuring events are processed** are two separate concerns. Tail sampling does not replace the Event Publication Registry, retry policies, or idempotency.

## 9. Tail Sampling in Multi-Collector Deployments

### 9.1. All Spans of a Trace Must Reach the Same Processor

The tail sampler needs to group spans by trace ID. If the root span arrives at collector A while the consumer span arrives at collector B, each collector sees only a partial trace and can make the wrong decision.

~~~mermaid
flowchart LR
    S["Services export spans"]
    LB["Trace-ID routing"]
    A["Tail sampler A"]
    B["Tail sampler B"]
    S --> LB
    LB -->|"Trace X"| A
    LB -->|"Trace Y"| B
~~~

When scaling to multiple collector instances, **consistent routing by trace ID** is required (for example, a gateway tier using a load-balancing exporter supporting trace-aware routing) so all spans of the same trace reach the same tail-sampling instance. Never split spans randomly per connection or round-robin if doing so can split a trace.

### 9.2. Late Spans and Long-Running Traces

The tail sampler only waits during decision_wait. If a consumer span arrives after a decision has already been made, that late span may be ignored in the initial decision or omitted from the exported trace, depending on processor version and cache configuration.

This is especially relevant for:

- Slow post-commit event listeners.
- Messages sitting long in a broker queue.
- Workflows spanning several minutes.
- Retries or DLQ redrives.

Do not set decision_wait excessively high just to bundle every potentially related business step. A workflow lasting many minutes may no longer fit well as a single trace. Design sensible span boundaries and correlation IDs, monitor message delays, and consider separating long executions into distinct traces with explicit business links.

### 9.3. Memory and Backpressure

The collector must hold spans in memory until deciding. Sudden traffic spikes, overly long traces, or excessive decision_wait can rapidly inflate memory usage. You should:

- Place memory_limiter before the tail sampler.
- Size num_traces based on concurrent traces and wait duration.
- Monitor memory, queues, dropped spans, and processor errors.
- Scale collectors with load while preserving trace-ID routing.
- Configure protective limits when the backend or downstream exporter slows down.

If the collector drops data due to memory exhaustion or full queues, policies cannot keep error traces it never received. Tail sampling increases retention of important traces, but provides no absolute guarantee when the pipeline is overloaded.

## 10. Measuring Effectiveness: Keeping Errors While Controlling Costs

Suppose there are 100,000 traces in one hour:

| Group | Trace count | Policy |
| --- | ---: | --- |
| Traces with ERROR status | 300 | Keep 100%. |
| Slow non-error traces | 700 | Keep 100%. |
| Remaining normal traces | 99,000 | Keep 5% baseline = 4,950. |
| **Total exported** | **5,950** | **5.95% of traces** assuming non-overlapping error/slow groups. |

This is an illustrative calculation. If error and slow groups overlap, unique exported traces will be lower than the sum of individual group counts. If additional policies apply or the error rate rises, the final export percentage changes.

Metrics to track:

- Total candidate traces/spans received by the collector.
- Traces kept by the tail sampler per policy.
- Traces dropped for failing to match policies.
- Traces currently awaiting decision and wait times.
- Collector memory and dropped spans.
- Error trace rate by service/module and actual error traces appearing in the backend.

Looking only at "final sampling rate 6%" is insufficient to declare the policy successful. Verify whether **all error traces with status ERROR reached the collector and were kept**.

### 10.1. Metrics Are Not Replaced by Tail Sampling

Metrics such as event counters, request rates, error rates, and histograms retain their own roles. Trace sampling must not cause loss of aggregate metrics:

| Signal | Answers |
| --- | --- |
| Counter/Timer | How many requests/events occurred? What are throughput and latency distributions? |
| Error rate | What is the error percentage across all instrumented traffic? |
| Tail-sampled traces | Which modules and spans did specific failed/slow executions traverse? |
| Module graph | What structural dependencies exist between modules? |
| Event Publication Registry | Did listener publications complete or do they still need recovery? |

Do not compute error rates by dividing error traces by total tail-sampled traces when baseline sampling dropped most successful traces. Use unsampled metrics to calculate rates across full traffic.

## 11. Common Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Error trace missing despite tail policy keeping ERROR | Head sampler dropped trace before collector, or span lacks ERROR status. | Have app send all candidate traces to tail sampler; check upstream parent sampling. |
| Collector does not see ERROR status | Exception not recorded on span, caught/swallowed, or convention omits error marking. | Record exceptions and span status properly; inspect raw spans before policy. |
| ERROR in logs yet tail sampler drops trace | Log level ERROR does not automatically set span status ERROR. | Check span status; configure instrumentation or marker policy appropriately. |
| Failing HTTP trace kept but failing listener outside trace | Context lost across executor or message boundary. | Use TaskDecorator for threads; Propagator/framework instrumentation for message headers. |
| Collector retains too many traces | Baseline too high, latency threshold too low, or overly broad policy match. | Inspect traffic distribution, tune policies, and measure unique trace rates. |
| Collector uses excessive RAM | High decision_wait, large num_traces/throughput, or overly long traces. | Capacity planning, memory limiter, add resources, or trim wait duration sensibly. |
| Trace missing trailing spans | Spans arrived after decision or collector received incomplete trace. | Increase decision_wait cautiously, check routing, and inspect message latency. |
| Single trace split across multiple collectors | Spans with same trace ID not routed to same instance. | Use trace-aware routing / load-balancing exporter. |
| Business errors missing from spans | HTTP 200 or exception treated as normal outcome. | Define business outcomes clearly and record appropriate markers/statuses. |
| Trace kept yet absent in backend | Exporter failure, downstream collector didn't receive, or backend dropped. | Check exporter queues, endpoints, auth/TLS, and backend ingestion. |
| Retry trace unlinked from initial request | Post-restart retry is a new execution with no active parent. | Use correlation IDs; accept a new trace when semantically correct. |
| Final trace rate far exceeds baseline | Error/slow policies retain extra traces; policy overlap or traffic shift. | Break down trace counts per policy and count unique traces, not summed percentages. |

### Quick Diagnostic Procedure

When an error trace is missing from the backend, check in order:

1. Did the request/service create a span?
2. Does the span carry status ERROR or the marker required by the policy?
3. Did the application export candidate spans to the collector?
4. Do upstream/downstream services share the head-sampling policy?
5. Did the collector receive all spans and hold the trace through decision_wait?
6. Did the tail-sampling policy match the trace?
7. Did the collector export successfully to the backend?
8. Did the backend store and index the trace?

Do not tweak sampling probability, policies, and exporter settings simultaneously before pinpointing which layer lost the trace.

## 12. Production Deployment Checklist

1. **Define errors to retain:** technical errors, business failures, slow traces, or specific attribute groups.
2. **Ensure error status:** exceptions or business failures must be recorded on spans evaluated by policy.
3. **Choose sampling architecture:** head sampling or tail sampling; if tail, ensure applications do not drop candidate traces before the collector.
4. **Configure Collector Contrib:** enable tail_sampling, memory limiter, and appropriate batch/exporters.
5. **Set baseline policy:** choose normal-trace percentage based on traffic and storage budget.
6. **Choose decision_wait:** base on processing duration and message/event delays rather than arbitrary guesses.
7. **Route by trace ID:** with multiple tail-sampling collectors, guarantee spans of the same trace reach the same processor.
8. **Monitor the collector:** memory, queues, dropped spans, pending traces, and export failures.
9. **Verify propagation:** across HTTP, executors, Kafka/RabbitMQ, and consumers.
10. **Keep independent metrics:** use request/error/event metrics to measure full-traffic rates.
11. **Protect telemetry:** never put personal data, tokens, or sensitive payloads in span attributes/baggage.
12. **Load-test and run failure drills:** verify error traces are kept both under normal load and near collector capacity limits.

## 13. Hands-On Exercises

### Exercise 1 — Observing Head Sampling Limits

Set application sampling probability to 5%, send 100 requests, and trigger several failing requests. Observe that the collector receives only a sample of traces. Explain why a tail policy cannot retain error traces already dropped by the head sampler.

### Exercise 2 — Configuring Tail Sampling

Set application head sampling to 100%, export OTLP to Collector Contrib, and configure three policies: keep ERROR, keep traces slower than 1 second, and 5% baseline. Send successful, failing, and slow requests. Verify each group appears in the backend.

### Exercise 3 — Swallowed Exceptions

Create a listener that catches an exception, logs it, and does not rethrow. Inspect the span status. If the status is not ERROR, practice recording the error explicitly or adding a policy attribute. Explain why an ERROR log does not automatically imply an ERROR span.

### Exercise 4 — Async Events

Have notification handle OrderPlaced via @ApplicationModuleListener. Verify context propagation and check whether the listener span shares the publisher's trace ID. Next, simulate a retry after restart and explain why the new trace can still be linked at the business level via a correlation ID.

### Exercise 5 — Tuning Decision Wait and Capacity

Test short and long decision_wait values under light load. Observe late-arriving listener traces, time until traces appear, and collector memory. Never carry lab test values straight into production without assessing throughput and concurrency.

### Self-Check Questions

**Question 1.** Why can't 5% head sampling guarantee keeping error traces?

**Answer:** The decision is made before the outcome is known. Traces dropped at the head never reach the tail sampler for evaluation.

**Question 2.** To let tail sampling keep all error traces, what must the application do?

**Answer:** Send full candidate traces to the collector, typically via 100% head sampling across participating services; the collector then decides which traces are exported onward.

**Question 3.** What does the status_code: ERROR policy rely on?

**Answer:** Span status recorded as ERROR; an ERROR log or swallowed exception does not guarantee the policy recognizes the failure.

**Question 4.** What problems can too short a decision_wait cause?

**Answer:** The collector may decide before consumer/listener or downstream spans arrive, evaluating the trace with incomplete information.

**Question 5.** Why do tail-sampling collectors require routing by trace ID?

**Answer:** Each processor must see all spans belonging to the same trace; splitting a trace's spans across instances can cause incomplete or wrong decisions.

**Question 6.** Does tail sampling replace event reliability?

**Answer:** No. It selects traces for storage; the Event Publication Registry, broker acknowledgements, retries, and idempotency handle event tracking and delivery guarantees.

## 14. References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, propagation, and exporters.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry, handlers, and context propagation.
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/): Tracer, Span, Brave/OpenTelemetry bridges, and context.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): configuring decision_wait, num_traces, and policies.
- [OpenTelemetry Collector — Scaling the Tail Sampling Processor](https://opentelemetry.io/docs/collector/scaling/): consistent trace routing and scaling tail sampling.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, tail sampling, and sampling concepts.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry spans, event metrics, and Insight Starter.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional event listeners and Event Publication Registry.

**Takeaway:** to retain error traces while storing only a small fraction of normal traces, do not drop traces at the head sampler before the collector sees them. Have applications send candidate traces to OpenTelemetry Collector, use tail-sampling policies to keep ERROR spans and slow traces, and pick a baseline for the remainder. To decide accurately, the collector needs complete spans, enough wait time, sufficient capacity, and all spans of a trace routed to the same processor. Metrics remain essential for measuring error rates across all traffic; tail sampling simply ensures the executions worth investigating are preserved.
