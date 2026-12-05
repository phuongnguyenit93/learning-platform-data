# Sampling in the Local Environment

When developing a Spring Boot application with **Spring Modulith**, you often want to see every application module a request passes through—for example, `order` calling `inventory`, then calling `payment`, and publishing an event to `notification`. Yet when opening the tracing backend, sometimes a request succeeds while its trace never appears. A common cause is **sampling**: the application only selects a subset of traces to record and export.

Spring Boot defaults to sampling roughly **10% of requests** to limit the volume of data sent to the trace backend. In a **local** environment, where traffic is typically low and the goal is debugging, you can raise sampling to **100%** via `management.tracing.sampling.probability: 1.0`. Then every new trace initiated by the application is selected under this sampling configuration.

This lesson belongs to the **Sampling** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application via module graphs, Actuator, event metrics, tracing, and context propagation. This lesson focuses on enabling full sampling when running locally, understanding trace flags and parent-based sampling decisions, inspecting results in the backend, and avoiding confusing sampling with instrumentation or metrics.

After this lesson, you will be able to:

- Explain sampling and why Spring Boot does not export every trace by default.
- Configure 100% sampling in the local profile.
- Distinguish head sampling from tail sampling and understand the limitations of each.
- Read trace flags in W3C `traceparent` and explain the effect of parent-based sampling.
- Inspect a trace spanning multiple Spring Modulith application modules.
- Distinguish trace sampling from aggregate metrics and event counters.
- Recognize scenarios where traces do not appear even though requests executed.

> **Version scope:** examples use Spring Boot 3.5.x with Micrometer Tracing. The `management.tracing.sampling.probability` property accepts values from `0.0` to `1.0`, defaulting to `0.1` in Spring Boot 3.5 documentation. The example configurations below are for local use; do not use 100% sampling as the production default without evaluating traffic and costs.

## 1. What is Sampling?

**Sampling** is selecting a subset of traces/spans to record and send to the observability system. A single trace may contain many spans: the incoming HTTP span, business spans in the `order` module, calls to `inventory`, payment spans, and spans related to event listeners.

Systems do not always need to store 100% of traces. In an application serving thousands of requests per second, storing every span can increase:

- Bandwidth from the application to the OpenTelemetry Collector.
- CPU and memory for creating, batching, and exporting spans.
- Storage capacity and query costs in the tracing backend.
- The volume of data operators must filter through during investigations.

Sampling reduces the number of traces stored while keeping a representative sample for analysis. However, if sampling is too low, a rare failure might never appear in stored data.

### Sampling Probability Example

Suppose an application receives 100 independent requests and sampling probability is `0.1`:

- Each trace has a 10% probability of being selected.
- The expected number of stored traces is around 10.
- There is no strict guarantee that exactly 1 out of every 10 requests produces a trace.
- You may observe 7, 9, 12, or another count depending on sampling decisions.

Setting probability to `1.0` selects every new trace within that sampler's scope. This is convenient locally because you typically want to reproduce and inspect every operation.

| Probability | Meaning | Common purpose |
| ---: | --- | --- |
| `0.0` | Selects no root traces under the ratio sampler | Testing non-export behavior |
| `0.1` | Selects roughly 10% of traces | Spring Boot 3.5 default |
| `0.5` | Selects roughly 50% of traces | Moderate load testing |
| `1.0` | Selects 100% of traces | Local, tests, and controlled investigations |

These ratios describe sampler probabilities, not exact counts over small batches of requests.

## 2. Configuring 100% Sampling for Local

In Spring Boot, configure the property under `management.tracing.sampling.probability`.

Create or update `src/main/resources/application-local.yml`:

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
```

This property tells Spring Boot to select every new trace according to the sampling probability setting. You do not need to write a custom sampler just to turn on 100% locally.

If you wanted a shared setting across all environments, you could put it in `application.yml`, though normally 100% sampling should stay inside the local profile to avoid accidentally applying it to staging/production.

Example `application.yml` keeping the default:

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 0.1
```

And `application-local.yml` overriding it:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

When the `local` profile is active, `1.0` from the profile file overrides the base `0.1` value.

### Running the Application with the Local Profile

With Maven Wrapper on Linux/macOS:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

On Windows PowerShell, use:

```powershell
.\mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=local
```

If running a built JAR:

```bash
java -jar target/shop-modulith.jar --spring.profiles.active=local
```

Confirm that the `local` profile is actually active via startup logs or deployment config. If environment variables or command-line arguments override the property, the runtime value may differ from the YAML file.

### A Tracing Pipeline is Required

100% sampling only decides which traces are selected. To see traces in the UI, the application still needs the appropriate components:

- Spring Boot Actuator and Micrometer Tracing.
- A tracing bridge, such as `micrometer-tracing-bridge-otel`.
- A matching exporter, such as an OTLP or Zipkin exporter.
- A running and reachable collector/backend.
- Instrumentation producing observations/spans for the operations being tested.

Without an exporter or backend, raising sampling to `1.0` will not create a trace UI on its own.

## 3. Testing a Flow Across Modules

Suppose a Spring Modulith application has these modules:

```text
com.example.shop
├── order
├── inventory
├── payment
└── notification
```

An order request might travel through:

```mermaid
flowchart LR
    HTTP["POST /orders"] --> O["order"]
    O --> I["inventory"]
    I --> O
    O --> P["payment"]
    P --> O
    O -.-> E["OrderPlaced event"]
    E -.-> N["notification"]
```

When tracing is configured and the corresponding boundaries are instrumented, an illustrative trace may look like this:

```text
Trace T1
└── HTTP POST /orders
    └── order.place
        ├── inventory.reserve
        ├── payment.capture
        └── event.publish OrderPlaced
```

If the `notification` listener runs asynchronously, its span may reside in the same trace if context is propagated properly, or appear in a separate trace depending on the event-processing design. Sampling does not automatically merge separate traces into one.

### Local Verification Steps

1. Start the trace backend or OpenTelemetry Collector.
2. Run the application with the `local` profile.
3. Send a `POST /orders` request with test data.
4. Retrieve the trace ID from log correlation or response/debug context if provided by the application.
5. Open the tracing backend and search by `service.name` or trace ID.
6. Verify the HTTP span, business spans, and instrumented module calls.
7. Repeat with a failing request to observe exceptions/status inside the trace.

Spring Boot automatically adds correlation IDs including `traceId` and `spanId` to logs when Micrometer Tracing is configured with defaults. This allows cross-referencing logs with a specific trace.

**Note:** not every Java method automatically creates a span. If you do not see an `inventory.reserve` span, check instrumentation and how the module API is invoked. Do not assume it is a sampling bug by default.

## 4. Head Sampling and Trace-Level Decisions

The Spring Boot property `management.tracing.sampling.probability` is typically used to configure application-side sampling probability. This is a form of **head sampling**: the decision is made early, when the trace starts, before knowing the final outcome of the request.

For example:

```mermaid
flowchart TD
    A["Request starts"] --> B["Create root span / trace ID"]
    B --> C{"Sampler decides"}
    C -->|"Sampled"| D["Record spans and export"]
    C -->|"Not sampled"| E["Do not export trace"]
    D --> F["Child spans follow sampling context"]
```

Head sampling has advantages:

- Early decision, simple to configure.
- Reduces the volume of spans processed and shipped.
- Typically preserves trace-level consistency when the decision is propagated via parent context.

Key limitation: the sampler does not yet know whether the request will succeed, fail, or take a long time when making its decision. Thus, at 10% sampling, an error trace can still be dropped if the initial decision did not select it.

Locally, 100% sampling prevents missing test requests due to probability. In production, choosing a ratio must balance traffic, cost, investigative needs, and retention policies.

## 5. Parent-Based Sampling and Trace Flags

In multi-service systems, a trace may begin at a gateway and pass into a Spring Boot application. The receiving service reads tracing context from headers, commonly W3C `traceparent`.

An illustrative `traceparent` has the structure:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Its parts:

| Component | Meaning |
| --- | --- |
| Leading `00` | Trace Context format version |
| `4bf9...4736` | Trace ID |
| `00f0...02b7` | Parent Span ID |
| Trailing `01` | Trace flags; sampled bit is enabled |

In the flags byte, the least significant bit (`0x01`) represents the sampled flag. For instance, `01` has the sampled bit set; `00` means this bit is unset.

A **parent-based sampler** decides based on the parent span's state:

- No parent: uses the root sampler to decide.
- Parent sampled: normally the child continues being sampled.
- Parent not sampled: normally the child is not sampled.
- Remote parents and local parents can have separate configuration branches.

This keeps services from making contradictory decisions, avoiding traces recorded partially in an upstream service while missing downstream segments.

### What Does This Mean Locally?

If you call the local application directly with no incoming `traceparent`, the request usually starts a new root trace and the application's sampling probability decides.

If you call through a gateway or test harness that already sends `traceparent`, a parent-based policy may respect the upstream sampled flag. Therefore, even if local sets probability to `1.0`, an unsampled parent can still prevent children from being recorded when using a matching parent-based policy.

When testing, try both cases:

1. Request without a `traceparent` header: the application starts a root trace and uses local sampling.
2. Request with a `traceparent` header with sampled flag on/off: observe behavior according to parent context and configured sampler.

Do not manually rewrite trace flags in production to force traces to record; understand upstream systems and shared sampling policies instead.

## 6. Distinguishing Head Sampling and Tail Sampling

**Tail sampling** decides after most or all spans of a trace have been received. Because more data is available, a tail sampler can select based on final outcomes:

- Keep all traces with errors.
- Keep traces exceeding a latency threshold.
- Keep a percentage of successful traces.
- Keep traces matching specific attributes or services.

Comparison:

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | When the trace starts | After the Collector receives the trace's spans |
| Knows final error/latency? | No | Can know if enough data has arrived |
| Application cost | Lower, early decision | Application may send more spans to the Collector |
| Operational complexity | Usually simple | Higher; must retain trace state for a duration |
| Best suited for | Local, simple ratio sampling, early data reduction | Production needing to keep error/slow traces by criteria |

A tail-sampling setup can use the Collector `tail_sampling` processor, though it requires configuring pipelines, decision wait, policies, and capacity. Spans belonging to the same trace must be routed to the same tail-sampling decision point; if spans are scattered across multiple Collectors without proper distribution, decisions may lack complete data.

### Why Does Local Usually Not Need Tail Sampling?

Locally, the goal is usually to inspect the trace of a request you just sent. A 100% head-sampling config is easy to understand, involves fewer moving parts, and helps verify instrumentation. Tail sampling is only worth adding locally when practicing error/latency retention policies or testing the Collector sampling pipeline itself.

An important note: if the application already head-dropped a trace before export, the Collector cannot recover those spans to tail-sample later. For tail sampling to decide on complete traces, required span data must reach the tail sampler.

## 7. Sampling Does Not Reduce Metrics and Event Counters

Sampling traces does not mean sampling all observability signals.

| Signal | Directly affected by trace sampling? | Examples |
| --- | --- | --- |
| Traces/spans | Yes | Only a subset of traces is recorded and exported |
| Micrometer counters/timers | No, under standard trace sampling configs | HTTP request count, latency metrics |
| Spring Modulith event metrics | No | `module.events.published` |
| Application logs | Not automatically | Business logs, error logs, correlation logs |

For example, an application publishes 100 `OrderPlaced` events. The `module.events.published` counter can still record all publications via instrumentation, while tracing exports only 10% of related traces. Never use trace counts stored in the backend to deduce exact counts of published events.

Aggregate metrics are the proper source for monitoring traffic, error rates, and trends. Traces are detailed samples for investigating individual executions. Both signals complement each other.

## 8. Local Profile and Configurations for Other Environments

Sampling configuration should be managed per profile to prevent accidentally running 100% in production.

For example:

```yaml
# application.yml
management:
  tracing:
    sampling:
      probability: 0.1
```

```yaml
# application-local.yml
management:
  tracing:
    sampling:
      probability: 1.0
```

```yaml
# application-staging.yml
management:
  tracing:
    sampling:
      probability: 0.25
```

```yaml
# application-production.yml
management:
  tracing:
    sampling:
      probability: 0.05
```

The staging/production ratios are only examples to illustrate profile separation. No single number fits every system. Production rates must be based on traces per second, Collector/backend capacity, retention, cost, and compliance requirements.

When running multiple replicas, each instance shares the same sampling configuration while each request is still decided according to its trace context. Do not assume "5% per instance" always yields an exact 5% in a small window; it is an expected rate over a sufficiently large set.

### Setting Sampling via Environment Variables

Spring Boot supports relaxed binding from environment variables to properties. For `management.tracing.sampling.probability`, the corresponding variable name is `MANAGEMENT_TRACING_SAMPLING_PROBABILITY`.

On Linux/macOS:

```bash
export MANAGEMENT_TRACING_SAMPLING_PROBABILITY=1.0
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

On Windows PowerShell:

```powershell
$env:MANAGEMENT_TRACING_SAMPLING_PROBABILITY = "1.0"
.\mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=local
```

Environment variable values can override YAML according to Spring Boot's property precedence. After startup, verify the active profile and effective runtime value; do not assume YAML files are the sole source of truth.

Do not use `1.0` as a global fallback if the same artifact is deployed across multiple environments.

## 9. Hands-On Local Sampling

### Step 1 — Check Dependencies

The application needs Actuator, a Micrometer Tracing bridge, and an exporter matching your backend. Example with OpenTelemetry/OTLP:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Versions should be managed by the Spring Boot BOM. If Spring Modulith provides module instrumentation via the Insight starter in your release line, add that dependency to observe the corresponding module boundaries. Exporters do not create spans on their own; they only ship spans that were created and selected for export.

### Step 2 — Configure Sampling

```yaml
# application-local.yml
management:
  tracing:
    sampling:
      probability: 1.0
```

### Step 3 — Start Backend and Application

Start the OpenTelemetry Collector/trace backend according to your project setup. Confirm the export endpoint is reachable before testing sampling. When using OTLP, the endpoint/transport must match the HTTP or gRPC receiver.

### Step 4 — Send Multiple Identifiable Requests

Send 5 test requests, each using a distinct synthetic order code. Save the corresponding trace IDs or correlation IDs. With 100% sampling and a working pipeline, the new traces created inside the application should appear in the backend.

### Step 5 — Lower Sampling to Observe the Difference

Temporarily change to:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

Restart the application or ensure the new configuration is loaded, then send a larger batch of requests. Retained trace counts will fluctuate around 10%, not necessarily matching exactly 1 in 10 over a small batch.

### Step 6 — Check Logs and Traces

Compare:

- Whether logs contain `traceId`/`spanId`.
- Whether the trace backend holds the matching trace.
- Whether instrumented module spans show proper parent-child relationships.
- Whether unsampled requests still execute business logic normally.

Sampling only decides whether trace data is recorded/exported per policy; it must never be used to toggle business logic.

## 10. Reasons Local Traces Fail to Appear

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Request runs but no trace appears | Low sampling or profile config not active | Confirm `local` is active and check effective probability |
| Set to `1.0` yet backend stays empty | Missing bridge/exporter or Collector not receiving data | Check dependencies, endpoint, and exporter/Collector logs |
| HTTP trace present but missing module spans | Module boundary not instrumented or code path bypassed that API | Check Spring Modulith Insight and call path |
| Trace at first service but missing downstream | Context/`traceparent` not propagated or parent unsampled | Inspect propagation headers and parent sampler |
| Only some test requests appear | Sampling is not 1.0, unsampled parent context, or another filter | Check runtime config and trace flags |
| Correlation logs present but no trace in backend | Trace not exported or wrong backend query | Check exporter, collector, and service/resource name |
| Async listener missing from root trace | Listener runs async, context not propagated, or new trace created | Check executor/message propagation and event ID |
| Traces appear late | Scheduled exporter batch/flush or slow backend ingest | Check batch delay, timeout, and Collector pipeline |
| Duplicate or missing spans after retry | Each retry may start its own execution/trace | Cross-reference trace ID, event ID, and business key |

### Quick Diagnostic Flowchart

```mermaid
flowchart TD
    A["No local trace visible"] --> B{"Is local profile active?"}
    B -->|No| C["Activate local profile and check properties"]
    B -->|Yes| D{"Sampling probability = 1.0?"}
    D -->|No| E["Check YAML, env, and command-line overrides"]
    D -->|Yes| F{"Does app create spans?"}
    F -->|No| G["Check instrumentation/Observation"]
    F -->|Yes| H{"Does Exporter/Collector receive them?"}
    H -->|No| I["Check bridge, exporter, endpoint, network"]
    H -->|Yes| J["Check backend query, service name, and ingest"]
```

Do not repeatedly raise sampling if the real root cause is a missing exporter, wrong endpoint, or absent instrumentation. Sampling cannot fix errors in those layers.

## 11. Precautions When Using 100% Local Sampling

100% sampling is very helpful for development, though it can generate large volumes of data if the application runs load tests or continuous API loops.

Key guidelines:

- Only enable 100% in local or tightly scoped test environments.
- Never send real customer data or sensitive information into traces just because full sampling is enabled.
- Use synthetic data and recognizable request attributes to locate traces quickly.
- Stop load generators and repeating jobs when no longer needed so the local backend does not fill up.
- When finished debugging, verify active profiles before deploying.
- Do not rely on sampling to count requests or events; use aggregate metrics for that goal.

If you need to observe a rare error in staging/production, consider tail sampling or criteria-based sampling policies rather than raising overall traffic sampling to 100% for extended periods. Tail sampling carries operational overhead and requires span data to reach the Collector before a decision is made.

## 12. Self-Check Lab Exercise

**Context:** a Spring Modulith application has `order`, `inventory`, `payment`, and `notification` modules. You want to view the complete trace of an order flow locally.

1. Configure `application-local.yml` with `management.tracing.sampling.probability: 1.0`.
2. Start the application with the `local` profile and confirm the sampling value is loaded.
3. Send one successful order request and one request with a payment failure.
4. Locate both traces in the backend; inspect the HTTP span, the `order` span, and instrumented module calls.
5. Publish `OrderPlaced`; check whether the `notification` listener shares the same trace. If it is in a different trace, check context propagation and event correlation.
6. Change sampling to `0.1`, send a sufficiently large batch of test requests, and compare stored traces against sent requests.
7. Confirm the `module.events.published` event counter still reflects publications via instrumentation without shrinking by the trace sampling ratio.
8. Send requests with `traceparent` sampled flag on and off to observe the effect of a parent-based policy if the system uses one.
9. Write a pre-commit checklist: local profile is not used for production, exporter/backend are working, trace data contains no sensitive info, and sampling matches its intended purpose.

**Expected outcome:** you can configure 100% sampling locally, locate test request traces, explain why low sampling can hide traces, and clearly distinguish sampling from instrumentation, propagation, and metrics.

## References

- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): default 10% sampling and `management.tracing.sampling.probability` configuration.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): value range and default value for sampling probability.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, tail sampling, benefits, and limitations.
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/): parent-based sampler, parent-based decisions, and sampled flags.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` format, trace ID, parent span ID, and trace flags.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability and event metrics.

**Takeaway:** local environments typically set sampling probability to `1.0` to avoid missing traces for test requests. Verify active profiles, parent context, instrumentation, exporter, and backend; a missing trace is not always caused by sampling.
