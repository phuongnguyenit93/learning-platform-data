# Module Identity in Observability Data

## 1. Why Identify Modules?

In a Spring Boot application organized with **Spring Modulith**, multiple *application modules* run inside the same process. Each module still has distinct business responsibilities and dependency boundaries: `orders` manages orders, `inventory` manages stock, and `notifications` sends notifications. Looking only at application-wide metrics such as HTTP response times or CPU makes it hard to tell **which module performed the work, which module called which, and at which boundary errors occurred**.

**Module identity in observability data** attaches a consistent logical identifier to activity belonging to an application module so you can connect data across the *module graph*, Spring Boot Actuator, metrics, traces, logs, and domain event handling. This is part of the observability model in **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: combining module-boundary documentation with runtime observability to compare **intended architecture** against **actual interactions**.

For example, when an order request is slow, `service.name=shop-app` only tells you the application is slow. If related activities also carry `app.module=orders` and `app.module=inventory`, you can isolate each module's step. The `app.module` field in this example is an **illustrative convention designed by a team**, not a claim that Spring Modulith always emits that exact tag name.

```mermaid
flowchart LR
    Client[HTTP POST /orders] --> Orders[orders]
    Orders -->|OrderPlaced| Inventory[inventory]
    Orders -->|OrderPlaced| Notify[notifications]

    Orders -.-> O1[Metrics / traces / logs]
    Inventory -.-> O2[Metrics / traces / logs]
    Notify -.-> O3[Metrics / traces / logs]
```

From an operations standpoint, the goal is not merely to find a module-name string. The goal is to determine accurately **who is executing**, **who initiated the interaction**, **who received it**, and **which operations belong to the same business execution**.

## 2. What Is a Module ID, and How Does It Differ from Other Identifiers?

A modular monolith application can have several layers of identifiers:

| Identifier | Scope | Example | Purpose |
| --- | --- | --- | --- |
| **Service/application** | Deployed application or workload | `shop-app` | Identifies the service in APM, metrics, and tracing |
| **Application module** | Functional boundary inside the application | `orders`, `inventory` | Groups operations by logical module |
| **Operation** | Business or technical operation | `place-order`, `reserve-stock` | Distinguishes operations within a module |
| **Module source/target** | Both ends of an interaction | `orders` → `inventory` | Analyzes interaction edges between modules |
| **Trace / span** | One request journey / one execution segment | `traceId`, `spanId` | Links steps belonging to the same execution flow |
| **Event / correlation ID** | One specific event or business request | `eventId`, `orderId` | Reconciles individual transactions and supports retries |
| **Instance** | One running replica of the application | Pod/instance ID | Pinpoints issues localized to a single deployment instance |

**A Module ID is not the same as `service.name`.** In a modular monolith, both `orders` and `inventory` can belong to `service.name=shop-app`; they do not have to be two independently deployed services. Nor should you use `traceId`, `orderId`, class names, or bean sequence numbers as module identifiers: those serve different purposes and are either dynamic or overly granular.

A module should have an **ID that is stable, unique within the application, and easy to map back to the module model**. Display names can be friendlier (`Order Management`), whereas dashboards and machine filters usually need a consistent ID (`orders`). Changing packages, display names, or module configuration should include checking the impact on historical observability data.

## 3. Deriving Identity from the Spring Modulith Model

Spring Modulith constructs the `ApplicationModules` model from code structure and the project's application-module conventions or declarations. It is the natural source of truth when listing valid modules. For example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryService.java
│   └── internal
│       └── StockRepository.java
└── notifications
    ├── NotificationService.java
    └── internal
        └── EmailGateway.java
```

With the default direct-subpackage module layout, the model typically detects `orders`, `inventory`, and `notifications`. However, **actual IDs must be verified against your project's model**, especially if your team customized module detection or configured names/boundaries.

You can verify structural validity and generate documentation as follows:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureTest {

    @Test
    void verifyAndDocument() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
```

`ShopApplication` is the root-package application class. This example requires appropriate test dependencies for Spring Modulith Core/Docs and compatible versions. `modules.verify()` checks architectural rules supported by the framework; `Documenter` generates structural documentation from the same model. **The module graph is the reference for verifying identity and static relationships**, while traces prove an interaction actually happened at runtime.

At runtime, Spring Modulith's Actuator component can expose module metadata through a management endpoint once dependencies are added and exposure is enabled for your version. You can compare the running application's module list with the generated docs. Verify exact endpoint names, JSON fields, and query capabilities against your version rather than hardcoding monitoring against an example response shape.

### 3.1. Mapping Rules Should Be Standardized

Example internal convention table:

| Module model | ID in observability data | Display name | Scope of responsibility |
| --- | --- | --- | --- |
| `orders` | `orders` | Orders | Create, update, cancel orders |
| `inventory` | `inventory` | Inventory | Check and reserve stock |
| `notifications` | `notifications` | Notifications | Email, business notifications |

If a project renames `notifications` to `messaging`, decide clearly when and how to update observability labels, refresh queries/dashboards, and account for historical metric continuity. With many modules, centralized mapping management reduces typos and prevents the same module from appearing under multiple names.

## 4. Observability Data Model with Module Identity

One design approach separates **the fixed identity of the deployed workload** from **per-operation context**:

```text
Resource / workload:
  service.name = shop-app
  service.version = 1.4.0

Operation / observation:
  app.module = orders
  app.operation = place-order
  outcome = success

Cross-module event:
  event.type = OrderPlaced
  source.module = orders
  target.module = inventory

Correlation (trace/log/event record):
  traceId = <trace ID>
  spanId = <span ID>
  eventId = <event ID>
```

`service.name` is the standard key in the OpenTelemetry ecosystem for identifying a service. The keys `app.module`, `app.operation`, `source.module`, and `target.module` in the listing above are an **application-level proposed schema**, not mandatory official OpenTelemetry semantic conventions or tag names guaranteed to be emitted by Spring Modulith. If your library version already provides another module attribute, prefer inspecting and reusing it—or normalizing at the collection layer—to avoid multiple labels for the same concept.

Several schema design principles:

1. **Same module, same ID everywhere**: metrics dashboards, traces, logs, and architecture catalogs must align.
2. **Distinguish the active module from interaction endpoints**: a span executing inside `inventory` carries `app.module=inventory`, even if the call originated from `orders`.
3. **Never turn dynamic metadata into module identity**: `orderId`, user IDs, emails, request IDs, and timestamps are not module IDs.
4. **Define clearly what an operation is**: e.g., `place-order` is a business operation, not necessarily a specific Java method name.
5. **Preserve interpretability of historical data**: when renaming IDs or splitting/merging modules, record changes in architectural documentation.

## 5. Adding Module IDs to Metrics

Metrics support trend analysis: error rates, throughput, average or percentile latencies, and processed event counts. Module labels let you slice those indicators along business boundaries.

Suppose a team defines a `shop.module.operation` timer tagged with `app.module`:

| Metric | `app.module` | `app.operation` | Meaning |
| --- | --- | --- | --- |
| `shop.module.operation` | `orders` | `place-order` | Order placement latency |
| `shop.module.operation` | `inventory` | `reserve-stock` | Stock reservation latency |
| `shop.module.operation` | `notifications` | `send-email` | Notification delivery latency |

Using Micrometer Observation, you can attach low-cardinality key values to a specifically tracked operation:

```java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderCommandService {

    private final ObservationRegistry observationRegistry;

    OrderCommandService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    void placeOrder() {
        Observation.createNotStarted("shop.order.place", observationRegistry)
            .lowCardinalityKeyValue("app.module", "orders")
            .lowCardinalityKeyValue("app.operation", "place-order")
            .observe(() -> {
                // Business logic for placing an order.
            });
    }
}
```

This is an example of **manual instrumentation** using Micrometer; it does not mean Spring Modulith requires every service to write this boilerplate. With `spring-modulith-observability`, the framework can instrument supported module entry points. Inspect existing observations and actual tags before adding manual wrappers to avoid duplicate spans/metrics or skewed statistics.

**Low cardinality** means a relatively small, stable set of values. `orders`, `inventory`, `place-order`, `success`, and `failure` are far better choices than per-order IDs. Putting `orderId` into metric labels can generate a new time series for nearly every request, driving up storage costs and slowing queries. In traces or logs, correlation IDs can be helpful, subject to data sensitivity and collection policies.

*Illustrative* PromQL query for a custom Micrometer timer exported to Prometheus:

```promql
sum by (app_module) (
  rate(shop_module_operation_seconds_count[5m])
)
```

This query applies only if the application **actually exports** a metric named `shop_module_operation_seconds_count` with labels normalized to `app_module`. Micrometer/Prometheus naming converters, timer settings, and library versions can alter exact names. Check `/actuator/prometheus` or your actual backend before building dashboards. Nor does a timer automatically provide percentile histograms unless distribution statistics are enabled.

## 6. Adding Module IDs to Tracing

Distributed tracing captures a request's journey through **traces** and **spans**. When relevant spans carry module IDs, you can tell how much processing time belongs to each module and which operations crossed module boundaries.

```text
trace: HTTP POST /orders                     service=shop-app
└── span: create order                       module=orders
    ├── span: save order                     module=orders
    ├── span: reserve stock                  module=inventory
    └── span: publish OrderPlaced            module=orders
        └── span: consume OrderPlaced        module=notifications
```

This is a logical diagram explaining the meaning of module labels. **Do not assume** all spans or parent–child edges above are auto-generated: actual output depends on instrumentation coverage, sampling, event execution style, and context propagation.

In a Spring Boot stack, Spring Modulith Observability combines Micrometer Observation with an appropriate tracing bridge to track interactions at framework-supported points. Depending on version, framework-generated span names and tag keys may differ from the example schema here. Inspect real traces in your collector to confirm where module identity appears, which spans carry it, and whether it stays consistent across upgrades.

To make traces useful for module verification, ask:

- **Are spans tagged with the actual executing module?** A listener in `inventory` should be identified as `inventory` work, even though the trace began in `orders`.
- **Are cross-module transitions visible?** When logic flows from `orders` to `inventory`, is trace granularity sufficient to show that handoff?
- **Does a single span represent multiple modules?** If so, pick sensible span boundaries rather than slapping one module label across the entire request.
- **Is a span missing because logic didn't run or due to instrumentation/sampling?** Absence of a trace does not prove absence of interaction.

A call surfaced in a trace may hint at an unexpected dependency, yet **traces alone do not prove module-rule violations**. Compare against `ApplicationModules`, the module graph, and `modules.verify()` results to determine whether a relationship is allowed.

## 7. Adding Module IDs to Logs

Logs help investigate specific failures with timestamps, exceptions, business details, and correlation keys. Useful fields typically include:

```json
{
  "level": "INFO",
  "service.name": "shop-app",
  "app.module": "inventory",
  "app.operation": "reserve-stock",
  "event.type": "OrderPlaced",
  "traceId": "<trace-id>",
  "message": "Stock reservation completed"
}
```

The structure above is an example normalized log format, not a format guaranteed by default by Spring Boot or Spring Modulith. Applications can use MDC, JSON encoders, tracing integrations, or log collectors to supply equivalent fields.

If you need to attach a module tag to MDC within a synchronous block, scope it cleanly so values never leak into subsequent requests:

```java
import org.slf4j.MDC;

void reserveStock() {
    try (var ignored = MDC.putCloseable("app.module", "inventory")) {
        // Logs emitted in this scope carry the module label.
    }
}
```

With thread pools, MDC context can be reused improperly if not scoped and cleared accurately; `putCloseable` removes the added key when exiting the block, preventing stale labels on worker threads. If the key may already have an earlier value, explicitly save and restore the prior value when business logic nests contexts. For async execution, verify context propagation on executors/listeners separately. Never assume loggers/encoders print MDC fields unless your log pattern or structured logging encoder is configured to include them.

Module identity should support log searches by `app.module=inventory` and `traceId=<id>` without stuffing user identifiers into metric tags. Logs should also distinguish normal business activity from technical errors, especially when listeners retry and process the same event multiple times.

## 8. Domain Events: One Event, Multiple Involved Modules

For instance, `orders` publishes `OrderPlaced`; `inventory` reserves stock, and `notifications` sends email. One event can be processed by multiple listeners, so distinguish the **publishing module (producer/source)** from each **consuming module (consumer/target)**.

```mermaid
sequenceDiagram
    participant O as orders
    participant E as Event publication
    participant I as inventory
    participant N as notifications
    O->>E: publish OrderPlaced
    E-->>I: deliver OrderPlaced
    E-->>N: deliver OrderPlaced
    I-->>E: completion / outcome
    N-->>E: completion / outcome
```

If event-handling logs in `inventory` blindly copy `app.module=orders` from the producer, telemetry **misattributes the executing module**. A clearer model is:

```text
Publish:
  app.module    = orders
  event.type    = OrderPlaced
  source.module = orders

Consume at inventory:
  app.module    = inventory
  event.type    = OrderPlaced
  source.module = orders
  target.module = inventory

Consume at notifications:
  app.module    = notifications
  event.type    = OrderPlaced
  source.module = orders
  target.module = notifications
```

For metrics, `source.module`, `target.module`, `event.type`, and `outcome` can serve as low-cardinality tags when modules and events are tightly controlled. `eventId` or `orderId` should correlate records or traces, never metric labels.

**Counting publications differs from counting deliveries/completions**: a single `OrderPlaced` publication can lead to two consumptions by two independent listeners. Never subtract listener executions from published events and treat the difference as "lost events" without defining the exact denominator and expectations. When using Spring Modulith's Event Publication Registry, compare publication status against your persistence, transaction, and retry configuration. Having a registry does not guarantee out-of-process side effects happen exactly once.

## 9. Context Propagation Across Synchronous and Asynchronous Boundaries

Trace context connects operations within the same execution journey. For synchronous calls on a single thread, instrumentation usually maintains context automatically. When handing off to `@Async`, an `Executor`, a thread pool, or delayed messages/events, trace and log correlation can break unless context is propagated appropriately.

Crucially, **trace context and module context have different meanings**:

- `traceId` links steps together; it typically needs to propagate across async boundaries when appropriate.
- `app.module` describes **the currently executing module**; it must be re-established at the target module's entry point rather than blindly inherited from the source module.
- `source.module` describes where the interaction originated; it may be passed via event payload or metadata for flow analysis.
- For persisted events reprocessed long after publication, a correlation ID or span link may fit better than forcing a direct parent–child span link.

A complete flow:

```mermaid
flowchart TD
    A[HTTP request / trace context] --> B[orders / app.module=orders]
    B --> C[Event OrderPlaced + correlation metadata]
    C --> D[Async listener / trace correlation]
    D --> E[inventory / app.module=inventory]
    D --> F[notifications / app.module=notifications]
```

Micrometer Context Propagation, properly configured executors, and Spring tracing integrations help carry context across async flows. Even so, verify **which executor the listener actually uses**, how metadata crosses any event broker, and replay timing. Even when trace context propagates successfully, module identity must still match the module executing at each step.

## 10. Using Module Identity to Reconcile the Graph and Runtime Behavior

The module graph depicts dependencies derived from source code. Runtime data observes interactions that actually occurred within a time window and within instrumentation/sampling coverage. Using a shared module ID, you can build a reconciliation table:

| Verification question | Primary source | Interpretation |
| --- | --- | --- |
| Is `orders` allowed to depend on `inventory`? | Module model, `verify()`, graph docs | Rules and static dependencies |
| Did a request actually go through `orders` then `inventory`? | Traces with module identity | Observed request path |
| How many stock reservations occurred and what is their latency? | Metrics by module/operation | Trends over time |
| Which listener failed while handling `OrderPlaced`? | Logs, traces, event status | Root-cause investigation of an incident |
| Which graph version is the running system executing? | Build metadata, module docs, Actuator | Ties runtime signals to the exact deployed version |

For example, the graph states `orders` only emits events for other modules to consume, yet traces show frequent direct calls into an internal bean of `inventory`. That is a **signal to inspect code and dependency design**. Keep in mind traces capture only instrumented paths; an edge absent from traces does not mean that edge does not exist.

Do not label cross-module transitions as "architecture violations": module interactions can be completely legitimate. Only relationships violating module rules count as violations; `modules.verify()` and code reviews remain the primary tools for validating dependency compliance.

## 11. Practice: Establishing and Verifying Consistent Identity

Suppose an application has three modules: `orders`, `inventory`, and `notifications`. Follow this workflow:

| Step | Action | Expected result |
| --- | --- | --- |
| 1. Confirm the model | Use `ApplicationModules` and generated docs to lock down module IDs | Stable, duplicate-free module list |
| 2. Confirm runtime | Compare Actuator metadata (if enabled) with the same build's graph | Metadata matches deployed version |
| 3. Check available instrumentation | Enable Spring Modulith Observability, Micrometer, and compatible tracing/exporters | Know exactly which spans and tags are emitted |
| 4. Standardize names | Define module IDs across metrics, traces, logs, and events | Each module appears under a single consistent ID |
| 5. Run the order flow | Send a create-order request and observe `OrderPlaced` | `orders` appears as producer and listeners belong to target modules |
| 6. Verify async | Check trace IDs, correlation, and module values inside listeners | Traces link appropriately; target modules are not mislabeled as the source module |
| 7. Audit metric cardinality | Inspect labels exported to the backend | No `orderId`, `userId`, or `eventId` appears as metric labels |
| 8. Inject controlled failures | Have a listener throw an exception in a test environment | Failed module, event type, and outcome are clearly identifiable |

Concrete diagnostic scenario:

1. Dashboards show latency for `app.module=inventory` rising while HTTP success rates remain high.
2. Pull a trace from an order request in that same time window and inspect the `reserve-stock` span for clues.
3. Filter logs by `app.module=inventory` and correlation ID to check for timeouts or database errors.
4. If the issue happens inside an async event listener, inspect publication/retry status; an earlier HTTP response does not prove the listener succeeded.
5. Cross-check the module graph to confirm `inventory` interacts through public contracts without unauthorized access into internal packages.

This is how **module identity becomes the join key across data**: linking static architecture, operational dashboards, and individual incident investigations.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `service.name` as module name | Cannot distinguish modules inside the same application | Keep service name for workload; add a module dimension where needed |
| Deriving module ID from class or method names | Labels break during refactors, fragmenting dashboards | Use the logical identifier of the application module |
| Copying source module onto all listeners | Traces/logs misattribute costs to the publishing module | Distinguish `app.module`, `source.module`, and `target.module` |
| Assuming every module automatically shares identical tags | Missing data or broken queries after upgrades | Inspect actual observations/spans/metrics and version docs |
| Putting order IDs into metric labels | High cardinality, wasted resources | Keep IDs for trace/log correlation per data policies |
| Treating missing spans as proof of no call | Wrong architectural conclusions due to sampling/instrumentation | Combine static graph, verification, and instrumentation checks |
| Assuming same trace means same module | All spans labeled `orders` even after entering `inventory` | Recompute/re-apply module context at module boundaries |
| Renaming module IDs without updating queries | Breaks dashboard and alert continuity | Version and manage ID changes and mappings |

## 13. Key Takeaways

Module identity is the **join key between Spring Modulith structure and observability data**. To use it effectively, start from the module model, define stable ID conventions, keep module IDs distinct from service/trace/event IDs, and apply them consistently across metrics, tracing, logs, and event lifecycles.

When interactions are asynchronous, propagate **correlation context** accurately while re-establishing the **active executing module** on the receiving side. Finally, runtime evidence reflects only what was observed; to verify architectural boundaries, always cross-check against the module graph and Spring Modulith verification tests rather than relying on a single dashboard or trace.
