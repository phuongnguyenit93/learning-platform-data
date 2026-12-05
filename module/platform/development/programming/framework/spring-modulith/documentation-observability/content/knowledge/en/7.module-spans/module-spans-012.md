# Distinguishing Module Spans from HTTP Spans

In a Spring Boot application organized with **Spring Modulith**, an HTTP request can traverse multiple **application modules** before returning a response. Tracing observes that path using **spans**. However, an HTTP span and a module-associated span answer **two different questions**: *"how was an external request served?"* and *"which areas of responsibility inside the modular architecture participated in processing it?"*

For example, a `GET /demo/orders/A-42/availability` request enters the `order` module and then calls the public API of the `inventory` module. One trace can contain an HTTP server span wrapping the request alongside module spans (if the Spring Modulith Insight integration instrumented those interactions). Even though they belong to the same trace, **each span's duration, name, meaning, and scope differ**. Understanding the distinction helps pinpoint bottlenecks, avoid double-counting time, and verify module boundaries while the application runs.

This lesson belongs to the **Module spans** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`: using Spring Modulith to generate application module boundary documentation, combining Actuator, metrics, tracing, and context propagation to observe system behavior. The focus is distinguishing **HTTP spans** from **module spans**; asynchronous event examples clarify the limits of each kind.

> **Version scope:** Spring Boot, Spring Modulith, and Micrometer change artifacts, span names, attributes, and instrumentation points across versions. Span/attribute names in diagrams are illustrative only. When applying this, verify your dependency tree, compatible versions, tracing configuration, and actual data in the backend.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **trace**, **span**, **parent span**, `traceId`, `spanId`, and tracing context.
2. Compare HTTP spans and module spans in terms of start point, end point, scope, meaning, and instrumentation source.
3. Read a trace containing an HTTP span wrapping module spans without summing nested span durations.
4. Distinguish the **static module graph** from **runtime-recorded module spans**.
5. Understand why a module span can exist **without an HTTP span**, or an HTTP span can appear **without module spans**.
6. Inspect differences in Spring Boot/Modulith using Actuator, Micrometer, tracing exporters, and backends.
7. Analyze the impact of async events, sampling, and context propagation on relationships between spans.

## 2. Foundation: A Trace Is Not a Single Span

In tracing, a **trace** is a collection of contextually linked units of work; each unit is recorded as a **span**. A span typically has:

| Component | Role |
| --- | --- |
| `traceId` | Groups spans belonging to the same trace or propagated trace context. |
| `spanId` | Identifier of a specific span. |
| `parentSpanId` (if any) | Links the current span to its parent span, forming an execution tree where appropriate. |
| Name / operation | Describes the instrumented operation. |
| Start time, end time, duration | Indicates the time interval wrapped by instrumentation. |
| Attributes | Extra details such as HTTP method, route, or module if supplied by the integration. |
| Status / error | How status and errors are recorded per the tracing integration. |
| Resource, e.g., `service.name` | Identifies the service or process producing telemetry. |

When a request traverses multiple steps, spans can be **parent–child** or siblings. A parent span's duration may **include** the durations of its child spans, so never sum durations across the whole tree to get request latency.

~~~mermaid
flowchart TB
    T["Trace ID = T1"]
    T --> H["HTTP server span: GET /demo/orders/{sku}/availability"]
    H --> O["Module span: order"]
    O --> I["Module span: inventory"]
    H --> L["Other: serialization / middleware / ..."]
~~~

This diagram is a **hypothetical span tree** if all points listed above are instrumented and context is preserved. A real trace might omit `order`, `inventory`, or `serialization` spans even though that code ran; how many spans appear depends on instrumentation.

## 3. What Is an HTTP Span?

An **HTTP server span** is created on the application side **receiving an HTTP request**. In Spring Boot, HTTP instrumentation from Spring MVC/WebFlux and the Micrometer ecosystem can create an observation for the request, converting it into a span when a matching tracing handler is configured.

An HTTP server span typically describes:

- **Entry point:** the HTTP request arrives at the server and is recognized by instrumentation.
- **End point:** request handling completes within the scope measured by HTTP instrumentation.
- **Name/attributes:** typically express the method, normalized route, status code, server name, or version-specific HTTP metadata.
- **Latency:** request processing duration at the HTTP server boundary, encompassing inner steps such as controllers, services, repositories, middleware, or waits.
- **Status:** HTTP response code and error signals per instrumentation rules. `200`/`201` does not guarantee post-response asynchronous tasks succeeded.

Conceptual example:

~~~text
Span: HTTP GET /demo/orders/{sku}/availability
Span kind: SERVER
HTTP method: GET
HTTP status: 200
Duration: 145 ms
~~~

This is an illustrative representation. Actual OpenTelemetry/Micrometer names and attribute keys may differ by semantic conventions, version, and HTTP instrumentation.

**An HTTP span understands the protocol and endpoint**, yet on its own it does not necessarily know which application modules the request traversed. If a request is slow at 145 ms, looking only at the HTTP span does not tell you whether the delay occurred in `order`, `inventory`, or an external operation.

### More Than Just Server Spans

When the application calls an external service over an HTTP client with client instrumentation active, tracing can create an **HTTP client span**, distinct from the receiving side's HTTP server span. Both are HTTP-protocol spans; neither is a **module span**.

In a modular monolith, a Java call from `order` to `inventory` normally **does not generate an HTTP client span**, because both modules can reside inside the **same Spring Boot process**. That is why module-level instrumentation is useful.

## 4. What Is a Module Span?

Within the scope of this lesson, a **module span** represents an execution segment tied to an **application module** or an interaction across a module boundary, generated when an instrumentation mechanism (such as Spring Modulith's observability/Insight feature in supported versions) produces that information.

Module spans help answer:

- At which step did the request enter or interact with the `inventory` module?
- How long did the instrumented module work take?
- Did an error occur inside the operation attributed to that module?
- Are module interactions following expected boundaries or revealing an unexpected call path to investigate?

Explanatory example of a module span:

~~~text
Span: [module interaction] inventory
Logical module: inventory
Operation: inventory.checkAvailability
Duration: 28 ms
~~~

**The names and fields above are readable placeholders**, not a claim that Spring Modulith always emits these exact span attributes. Check your actual backend to see exact span names and attribute keys for your active integration.

Spring Modulith builds an **application module** model from the base package and application structure. Its observability integration can use that model to recognize interaction boundaries. Whether module spans are produced depends on enabling the right integration, calling methods within the instrumentation scope, and how the call occurs (for example, whether it passes through a proxy/interceptor).

**A module span represents logical work inside the architecture**, not a network call or separate microservice. Multiple application modules can share the same `service.name` and JVM.

## 5. Comparing HTTP Spans and Module Spans

| Criterion | HTTP server span | Module span |
| --- | --- | --- |
| Unit described | An HTTP request at the server | An execution segment/interaction tied to an application module |
| Primary boundary | HTTP protocol and server request lifecycle | Module boundary / instrumentation point in logical architecture |
| Information source | Spring Boot/Micrometer HTTP instrumentation | Spring Modulith Insight or corresponding module instrumentation |
| Typical start | When server instrumentation begins handling the request | When a call enters an instrumented module point |
| Typical end | When the measured request scope completes | When the module-associated execution segment completes |
| Filtering data | Method, normalized route, HTTP status, service | Module, operation, outcome, and attributes if instrumented |
| Required stack | HTTP stack with observation and tracing integration | Module model + matching instrumentation + tracing integration |
| Mandatory whenever a request runs? | No, depends on instrumentation configuration | No; not every module call necessarily creates a span |
| Can appear without HTTP? | Server HTTP span: no, since there is no HTTP server request | Yes, if background jobs/listeners are instrumented |
| Latency reflected | Latency at the HTTP server scope | Duration of the module-attributed instrumented operation |
| Count per request | Typically one server span per instrumented HTTP request | Zero, one, or many module spans |
| Shows static structure? | No | No; module spans reflect runtime behavior and must be compared against the module graph separately |

Useful intuition: **an HTTP span is the HTTP caller's view; a module span is the internal architecture designer's view.** The two perspectives complement one another, so one request can carry both without redundant measurement.

## 6. Example: A Request Traversing Two Application Modules

Suppose the application is structured as:

~~~text
src/main/java/
└── com/example/shop/
    ├── ShopApplication.java
    ├── order/
    │   └── OrderAvailabilityController.java
    └── inventory/
        └── InventoryAvailability.java
~~~

Under standard discovery from the application class in `com.example.shop`, the two direct sub-packages `order` and `inventory` can be recognized by Spring Modulith as two application modules.

Startup class:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

The `inventory` module exposes a simple API:

~~~java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryAvailability {

    public boolean isAvailable(String sku) {
        // For call-path illustration only; real logic queries stock records.
        return sku != null && !sku.isBlank();
    }
}
~~~

The `order` module houses the HTTP entry point and calls `inventory`:

~~~java
package com.example.shop.order;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderAvailabilityController {

    private final InventoryAvailability inventory;

    public OrderAvailabilityController(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/demo/orders/{sku}/availability")
    public boolean check(@PathVariable String sku) {
        return inventory.isAvailable(sku);
    }
}
~~~

Running this requires the Spring MVC/Web starter and other application dependencies. This example **neither persists orders nor reserves stock**; it uses a read-only check API so interactions are easy to reproduce. `InventoryAvailability` sits in the root package of the `inventory` module, making it a public API under default conventions.

### Two Diagrams Viewing the Same Request

The **static module graph** expresses the dependency because `order` references the `inventory` API:

~~~mermaid
flowchart LR
    Order["Module order"] -->|"Java call / dependency"| Inventory["Module inventory"]
~~~

A **runtime trace** might depict:

~~~mermaid
flowchart TB
    HTTP["HTTP SERVER: GET /demo/orders/{sku}/availability
    duration 145 ms"]
    OrderSpan["MODULE: order
    duration 100 ms (illustrative)"]
    InvSpan["MODULE: inventory
    duration 28 ms (illustrative)"]
    HTTP --> OrderSpan
    OrderSpan --> InvSpan
~~~

This span tree is **only a hypothetical rendering** if all segments are instrumented and tracing context aligns. Depending on version and instrumentation scope, the backend might show the HTTP span and only a span for entering `inventory`; that does not invalidate the module graph.

If the request returns `200` in 145 ms and the `inventory` module span takes 28 ms, we can state that **the instrumented segment of that module took 28 ms within the observed request**. You cannot conclude all remaining time belonged exclusively to `order`: latency can include HTTP routing, serialization, security filters, databases, internal networking, or uninstrumented code.

## 7. Parent–Child Relationships and Reading Duration Accurately

Suppose a trace has relative timestamps:

| Span | Start | End | Duration |
| --- | ---: | ---: | ---: |
| HTTP server | 0 ms | 150 ms | 150 ms |
| Module `order` | 12 ms | 132 ms | 120 ms |
| Module `inventory` | 35 ms | 65 ms | 30 ms |
| Repository inside `inventory` (if instrumented) | 40 ms | 60 ms | 20 ms |

These spans are nested, so **do not** add `150 + 120 + 30 + 20 = 320 ms` and call that request latency. Latency at the HTTP scope remains 150 ms. Adding up 320 ms counts overlapping time intervals multiple times.

~~~text
Illustrative timeline (unit: milliseconds)

HTTP server: [0 ........................................ 150]
order:             [12 ........................... 132]
inventory:                  [35 ....... 65]
repository:                    [40 ... 60]

inventory lies inside order's measurement interval;
repository lies inside inventory's measurement interval.
~~~

In practice, the tracing backend's timeline chart makes nested intervals clear. When investigating latency:

1. Check **HTTP server duration** to see how long callers waited on the measured server side.
2. Check **module span duration** to see how long instrumented work inside the module took.
3. Check child spans such as JDBC/HTTP clients if present, to see whether the module waited on downstream calls or spent time locally.
4. Inspect **uninstrumented gaps**; do not attribute them blindly to one module without data.
5. When work runs in parallel, look at overlap and the *critical path* rather than summing durations.

A "long" module span can also consist mostly of **waiting on external I/O**; the module name identifies who orchestrated the operation, not the granular root cause.

## 8. Module Spans Can Exist Without Any HTTP Request

Not every business operation in Spring Boot starts with HTTP. An application can initiate work via:

- `@Scheduled` jobs.
- Application events and after-commit listeners.
- Message consumers (Kafka/RabbitMQ) or stream processors.
- CLIs or background startup tasks.
- A Java call from another component in the same JVM.

Along these paths, there will be **no new HTTP server span** because no HTTP server request occurred. Nevertheless, module instrumentation or manually added observations can create module-related spans when tracing context is active.

Event flow example:

~~~mermaid
sequenceDiagram
    participant User as Client
    participant Order as order
    participant Inv as inventory listener
    participant Trace as Tracing backend
    User->>Order: POST /orders
    Order->>Trace: HTTP + order spans (if instrumented)
    Order->>Order: Publish OrderPlaced
    Order-->>User: 201 Created
    Note over Order,Inv: Listener may run async, after commit
    Order-->>Inv: OrderPlaced
    Inv->>Trace: Listener/module span (if instrumented)
~~~

If the listener runs on a new thread without propagating tracing context, the listener's span may start a **new trace**, appear standalone, or lose trace context entirely. That is why "missing child span under HTTP" cannot serve as proof that the listener did not run.

### Distinguishing Context Propagation and Transaction Propagation

| Mechanism | Purpose | What is not guaranteed |
| --- | --- | --- |
| **Trace context propagation** | Links/correlates spans and logs across threads/processes | That the event succeeded |
| **Transaction context** | Manages commit/rollback within one transactional scope | Surviving automatically across async after-commit listeners |
| **Event Publication Registry** if configured | Tracks publication lifecycle for reliability | Automatically exporting module spans or complete event metrics |
| **Event ID / idempotency key** | Tracks and prevents duplicate business processing | Replacing tracing instrumentation |

For async work with an independent lifecycle, a **span link** or business correlation ID can be better suited than forcing every span into an endlessly stretching parent–child tree. Representation depends on your tracing integration and event design.

## 9. When Do You Only See HTTP Spans Without Module Spans?

This is a common real-world scenario. Having an HTTP span proves **HTTP instrumentation and the tracing pipeline worked for that request**; it does not guarantee module instrumentation is active.

| Possibility | Clues | What to check |
| --- | --- | --- |
| Missing matching Spring Modulith Insight | Only HTTP/JDBC spans appear | Modulith observability dependencies and config for your version |
| Wrong root package for module detection | Graph misses `order`/`inventory` | `ShopApplication` root, module graph, and detection strategy |
| Call never crossed a module boundary | Only one module or zero modules appear | Package layout, API placement, and actual code path |
| Call bypassed proxy/interceptor | Service ran yet module observation missing | Instrumentation mechanism, self-invocation, bean types, and call site |
| Method/bean outside instrumentation scope | Some methods produce spans while others do not | Exact scope supported by your version |
| Trace dropped by sampling or export filter | Incomplete spans in backend | Sampler, collector processors/exporters, query time range |
| Context broken at async boundary | Listener lands in another trace | Executor, task decorator, tracing headers |
| Backend query mismatch | Trace exists yet span-name filter misses it | Search first by service/time/trace ID, then inspect span attributes |

Conversely, **having a module span without an HTTP span** can be completely valid when the module is invoked by a scheduler, event listener, or message consumer outside HTTP.

A clean isolation strategy splits the question into five checks:

1. Does the **graph** recognize the modules properly?
2. Did **runtime execution** actually invoke the expected API/consumer?
3. Did **instrumentation** create an observation/span for that call site?
4. Did **tracing/export** retain and transmit the data?
5. Is the **backend/query** showing the right time range and service?

## 10. Enabling and Checking Spans in Spring Boot / Spring Modulith

A reference Maven dependency set with versions managed by a compatible BOM/parent:

~~~xml
<dependencies>
    <!-- REST endpoint / Spring MVC for example -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <!-- Actuator + Micrometer -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <!-- Module-level observability in supported Modulith versions -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
    </dependency>
    <!-- Illustrative tracing bridge and OTLP exporter -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

Not every project needs to declare this entire list: some starters already pull in related dependencies. Inspect the dependency tree and BOM for your Spring Modulith version; mismatches can result in missing instrumentation or startup errors.

Sample `application.yml` for **local/test**, assuming an OTLP/HTTP receiver runs at `localhost:4318`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

Meaning:

- Actuator helps inspect health and meters; having Actuator **is not enough** to export traces.
- A matching tracing bridge and exporter are required for observations to become spans shipped to a backend.
- Sampling `1.0` is convenient for exercises, yet should not be used by default in production due to storage/performance cost.
- An OTLP endpoint only works when a receiver listens there; in Docker/Kubernetes, `localhost` refers to the application's own container and **does not point to the Collector**.
- Spring Modulith Insight observes modules within its version-supported scope; **there is no promise that every Java method gets a module span**.

### Verifying with a Concrete Request

After starting the sample application and tracing backend:

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/demo/orders/A-42/availability
~~~

In PowerShell, use `curl.exe` if `curl` maps to another alias. Check in order:

1. The endpoint returns `200` and expected data.
2. The tracing backend shows an **HTTP server span** for the called path under the application's service.
3. Within the same trace, a **module span** or module interaction span provided by Spring Modulith appears **if the integration actually instrumented that call site**.
4. Compare real names/attributes against the module graph: do they involve `order` and `inventory` as expected?
5. Check start/end/duration and parent–child links; do not sum durations of nested spans.

If only the HTTP span appears, verify the module graph and instrumentation scope before changing already-working exporter configs.

### Role of Actuator and Metrics

`/actuator/metrics` lets you inspect meters registered in the application. An observation can produce a timer when a matching metric handler is active, yet **a timer is not a span**. A tracing backend is where you look for spans and trace trees.

With a Prometheus registry, `/actuator/prometheus` can expose measurements for Prometheus scraping. Different versions use different meter/tag names; do not assume module spans always generate a fixed-name metric or that a timer always includes histogram buckets for p95.

## 11. When to Add Manual Business Spans

A module span tied to an architectural boundary tells you which module executed an operation, yet may lack detail on why work inside the module was slow. You can instrument a business step manually using Micrometer Observation:

~~~java
package com.example.shop.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class StockReservationService {
    private final ObservationRegistry observations;

    public StockReservationService(ObservationRegistry observations) {
        this.observations = observations;
    }

    public void reserve() {
        Observation.createNotStarted("shop.stock.reserve", observations)
                .lowCardinalityKeyValue("application.module", "inventory")
                .lowCardinalityKeyValue("operation", "reserve")
                .observe(this::persistReservation);
    }

    private void persistReservation() {
        // Replace with real business operation.
    }
}
~~~

With `TracingObservationHandler` and an active context, this observation **can** create a business span inside the HTTP or module span. That span is **explicitly created by the application**; do not confuse it with module spans created by Spring Modulith Insight.

An ideal hierarchy might look like:

~~~text
HTTP server span
└─ Module interaction: inventory
   └─ Business observation: shop.stock.reserve
      └─ Database span (if instrumented)
~~~

Do not add extra wrappers if framework instrumentation already provides sufficient detail. Too many spans add overhead and clutter traces; add them only when needed to answer a specific question.

**Cardinality note:** metric labels `application.module=inventory` and `operation=reserve` have bounded values, making them suitable for metrics. Avoid using `orderId`, email, `traceId`, or dynamic data as low-cardinality labels; if identifying data is genuinely needed for troubleshooting, consider logs/span attributes under data protection policies.

## 12. Reading Errors and Status: Never Confuse HTTP Success with Module Success

Several common situations:

| Situation | HTTP span | Module span | Sound conclusion |
| --- | --- | --- | --- |
| Controller calls `inventory` synchronously, all succeeds | Likely status `200` | `inventory` span ends normally | Instrumented path worked; check actual duration |
| `inventory` throws exception and HTTP returns `500` | May record HTTP error/status | May record error on module operation | Fault lies on measured code path; check stack trace/logs and domain state |
| `inventory` throws exception, controller catches and returns `200` | HTTP span may reflect `200` response | Module/business span may record exception per instrumentation | HTTP status does not guarantee all inner steps succeeded |
| HTTP returns `201` then async listener fails | HTTP span already completed cleanly | Listener may have its own span or separate trace | Must inspect consumer/event publication, not infer from HTTP |
| HTTP span exists, module span missing | Request instrumented at HTTP layer | Unknown whether module ran | Check discovery, instrumentation points, sampling, context, export |
| Module-related span from scheduled job | No HTTP server span | Module/operation span may exist | Runtime flow started from background task, completely valid |

Beyond error status, inspect **logs**. Micrometer Tracing with appropriate logging configuration can inject `traceId`/`spanId` into MDC so you can find logs for the same trace. However, logs have their own pipeline; exporting spans via OTLP **does not automatically** ship logs to the same backend.

## 13. Hands-On: Proving the Two Span Types Do Not Replace Each Other

Run this in a local/test environment where you can actively generate traffic and errors.

### Experiment A — Inspecting HTTP Only

1. Start the application with HTTP instrumentation and a tracing backend.
2. Call `GET /demo/orders/A-42/availability` three times.
3. Open a trace and record HTTP span name, HTTP status, duration, and `service.name`.
4. Write down what **the HTTP span proves**: the request was instrumented and processed in the measured window. Write down what **remains unknown**: which modules the request traversed and whether uninstrumented internal segments ran.

### Experiment B — Cross-Checking the Module Graph and Module Spans

1. Run structural verification in a test using Spring Modulith, e.g.:

   ~~~java
   package com.example.shop;

   import org.junit.jupiter.api.Test;
   import org.springframework.modulith.core.ApplicationModules;

   class ModularityTests {
       @Test
       void respectsModuleBoundaries() {
           ApplicationModules.of(ShopApplication.class).verify();
       }
   }
   ~~~

2. Confirm modules `order` and `inventory` and the public API relationship established in the sample code.
3. Enable/verify the appropriate Spring Modulith Insight setup and repeat the request from Experiment A.
4. If module spans appear in the trace, record their names/attributes/durations. If absent, record **NOT OBSERVED** and sequentially inspect module detection, instrumentation, and exporter; never fabricate spans.
5. Explain the difference between the static dependency `order → inventory` and a single traced runtime interaction.

### Experiment C — Operations Not Initiated by HTTP

1. Create or run a test scheduled job/event listener that calls the `inventory` API.
2. Determine whether telemetry appears on this branch and whether it shares the previous request's trace.
3. If the listener is async, check executor and context propagation; never conclude the listener failed merely because the HTTP trace lacks a child span.
4. Cross-check execution counts against metrics/logs to verify the work genuinely ran.

### Result Recording Table

| Invocation | HTTP server span | Module span | Trace context | Business evidence |
| --- | --- | --- | --- | --- |
| HTTP calling `order → inventory` | … | … | … | … |
| HTTP returning error | … | … | … | … |
| Listener running after commit | … | … | … | … |
| Scheduled job calling module | … | … | … | … |

When collecting results, record **actual** span and attribute names rather than relying on illustrative placeholders. If sampling is set low, raise it appropriately in local tests to capture sufficient data, then restore operational policies afterward.

## 14. Self-Check Questions

1. Why do a `150 ms` HTTP server span and a `30 ms` `inventory` module span not mean the request took `180 ms`?
2. If an HTTP span shows `GET /orders/{id}` is slow, what additional detail from module spans helps isolate the bottleneck?
3. Why do two modules in the same Spring Boot process typically share `service.name`, even when module spans have different names?
4. Why might the module graph show a dependency edge while the tracing backend shows no module span for a request you just sent?
5. Can a module span exist without an HTTP server span? Give two examples.
6. An asynchronous listener fails after HTTP returns `201`: which signals besides the HTTP span must you monitor?
7. Does adding a manual observation inside `inventory` mean Spring Modulith automatically instrumented that module?
8. When traces and logs do not share the same ID in an async listener, where should you inspect context propagation?
9. Is a 300 ms "`inventory` module" span enough to prove Java code inside the module spent 300 ms on CPU?
10. If the tracing exporter stops working while Actuator metrics still increment, what can you conclude about the observability stages?

## 15. Summary

An **HTTP server span** describes a request at the HTTP protocol boundary. A **module span** describes an execution segment instrumented along the responsibility boundaries of an **application module**. Appearing together in one trace, they offer two complementary slices: the server-side HTTP experience and how internal logical components participated in processing.

To use both span types properly, combine **Spring Modulith's module graph**, **Micrometer Observation/tracing**, and **Actuator and metrics**, then verify actual data in the backend. Never sum nested span durations, never mistake a module span for a network call, never use HTTP status to assert async listener success, and never treat a missing span as proof a module did not run. Runtime conclusions about modular architecture must be cross-checked against instrumentation, context propagation, and business state.
