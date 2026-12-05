# Documenting module spans and invocation types

## 1. Purpose of module span documentation

In the **Operations Documentation** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** course, we learn how to record and interpret module entry spans produced by Spring Modulith. A trace can contain HTTP spans, database spans, message spans, and module spans. Module spans help operators recognize when a call enters an application module's API, which module receives the call, and whether that call is a bean invocation or an event listener invocation.

Good operational documentation should answer:

- Which module was invoked?
- Did the call enter the module via a Spring bean or an event listener?
- Which method was executed?
- Which trace does the span belong to, and what parent/child spans exist?
- What are the execution duration and error status?
- Which attributes can be used to filter traces, and which attributes should not be turned into metric labels?
- When a span is missing or has the wrong invocation type, where should you investigate?

This lesson focuses on the **module entry span** and the `module.invocation-type` attribute. Examples use the `order`, `payment`, and `inventory` modules to demonstrate how to write span profiles, read traces, and build runbooks.

**Learning objectives**

1. Understand at which boundary a module entry span is created.
2. Distinguish `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`.
3. Interpret the two invocation types: `bean` and `event listener`.
4. Distinguish invocation type in a trace from dependency type in a module graph.
5. Write operational documentation for bean invocations and event listener invocations.
6. Use module attributes to filter traces and trace calls across modules.
7. Recognize limitations of instrumentation, cardinality, and asynchronous processing.
8. Standardize the investigation workflow when a module span is missing, has incorrect attributes, or encounters errors.

## 2. What is a module entry span?

Spring Modulith can observe interactions between application modules using Micrometer Observation. When observability support is enabled, Spring components belonging to an **application module's API** are equipped with an interceptor to record calls entering the module. The corresponding observation can be converted into a span in a distributed trace when the application has configured Micrometer Tracing and an appropriate exporter/backend.

For example, the `order` module calls a Spring bean exposed by the `payment` module. The trace might have the structure:

```mermaid
flowchart TD
    A["HTTP request: POST /orders"] --> B["Module entry span: order"]
    B --> C["Module entry span: payment"]
    C --> D["HTTP client span: payment gateway"]
    C --> E["Database span: payment store"]
```

A module entry span identifies **a call boundary entering a module**. It is not a span for every line of code, every private method, or every internal operation. A module may have many internal components, but only components belonging to its API are observed by Spring Modulith via the module entry mechanism.

### 2.1. Instrumentation scope

You need to verify whether a component actually belongs to the module's API. Spring Modulith inspects the package structure and declared API packages/named interfaces. An unexposed internal Spring bean might not produce a module entry span when another module calls it directly.

Example package structure:

```text
com.acme.shop
├── order
│   ├── api
│   │   └── OrderService.java
│   └── internal
│       └── OrderRepositoryAdapter.java
├── payment
│   ├── api
│   │   └── PaymentOperations.java
│   └── internal
│       └── GatewayClient.java
└── inventory
    ├── api
    │   └── InventoryOperations.java
    └── internal
        └── StockRepository.java
```

When `OrderService` calls `PaymentOperations` through the exposed API, the call entering `payment` can be recorded with a module entry span. If external code directly accesses an internal class outside the API, that is a sign to review module boundaries and instrumentation scope.

**Do not use the count of module spans to infer the total number of methods executed.** A trace reflects the instrumented module entry points, not the complete call graph of every method in the JVM.

### 2.2. Conditions for observing spans

For a module entry span to appear in a trace, the main conditions are:

1. The application has Spring Modulith observability support.
2. The invoked component is a Spring bean belonging to a recognized module API.
3. The call actually goes through the Spring-managed proxy/interceptor.
4. Observation registry and Micrometer Tracing are configured.
5. The tracing exporter sends spans to the backend, and the trace is retained per sampling/retention policies.

You can use `spring-modulith-starter-insight` to enable both Spring Modulith Actuator and observability support together. If only instrumentation is needed, use `spring-modulith-observability-core` at runtime. Tracing/exporter dependencies and backend configuration must still match the application's observability platform.

## 3. Four attributes to record in operational documentation

Spring Modulith defines four tag keys for module entry spans:

| Attribute | Meaning | Usage |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the application module | Stable module filtering, cross-checking with module graph |
| `module.name` | Human-readable display name of the module | Displayed in traces and reports |
| `module.invocation-type` | Type of call entering the module | Distinguishes bean invocation from event listener invocation |
| `module.method` | Method executed in the module | Identifies the entry method to investigate |

### 3.1. module.identifier

`module.identifier` is the technical identifier of the module. For example, `payment` or `inventory`. This is the attribute to use as a filter key and for linking to the module graph.

Record the technical identifier using the exact value emitted in traces. Do not replace it with a display name, package name, or service name. When a module is renamed, update operational documentation and dashboard filters accordingly.

### 3.2. module.name

`module.name` is the human-readable display name of the module, such as `Payment` or `Inventory Management`. Display names help dashboard readers recognize modules faster, while `module.identifier` is better suited for technical correlation.

Do not assume these two values are always identical. A module can have technical identifier `payment` while its display name is `Payment Processing`.

### 3.3. module.invocation-type

`module.invocation-type` describes how the module was entered at the entry point. Spring Modulith documentation describes two cases:

- `bean`: a call entering a Spring bean belonging to the module's API.
- `event listener`: a call entering a method handling an application event for the module.

This attribute distinguishes two different integration paths. When you see `bean`, look for the caller and the invoked API method. When you see `event listener`, look for the event type, publisher, listener method, and event processing status.

Rendered names in a backend may be influenced by conventions or exporters. When building filters, dashboards, or alerts, inspect the actual exported values rather than assuming capitalization, hyphens, or string normalization.

### 3.4. module.method

`module.method` records the method executed at the module entry point. Examples: `authorize`, `reserveStock`, or `onOrderCompleted`.

In the Micrometer API, `MODULE_METHOD` belongs to the **high-cardinality key** group. Method names can grow as code evolves or when there are many entry methods. Therefore:

- Use `module.method` for reading traces, investigative filtering, or displaying span details.
- Do not add method names as metric labels without clear cardinality bounds.
- Do not combine method names with request IDs, order IDs, user IDs, or payloads to create metric dimensions.
- Use low-volatility attributes such as module identifier and invocation type for aggregate statistics.

The three attributes `module.identifier`, `module.name`, and `module.invocation-type` are low-cardinality keys in the observation definition; `module.method` is a high-cardinality key. This is an important distinction when designing dashboards and metrics.

## 4. Distinguishing bean invocation and event listener invocation

The two invocation types have different operational meanings.

| Aspect | Bean invocation | Event listener invocation |
| --- | --- | --- |
| Invocation type value | `bean` | `event listener` |
| Entry point | Method on a Spring bean in the module API | Listener method handling an application event |
| Direct caller | Component or module calling the bean API | Event publisher / event multicaster / event processing mechanism |
| Evidence to record | Caller module, API bean, method | Event type, publisher module, listener module, listener method |
| Investigation question | Why did another module call this API? | Which event triggered the listener and did the listener succeed? |
| Supporting evidence | Parent span and child spans of the bean | Event publication registry, event type, listener logs, and trace |

### 4.1. Bean invocation

A bean invocation occurs when a component enters a module API via a Spring bean. For example, the `order` module calls `PaymentOperations.authorize` in the `payment` module:

```java
package com.acme.shop.payment.api;

import org.springframework.stereotype.Service;

@Service
public class PaymentOperations {

    public PaymentReceipt authorize(OrderId orderId) {
        // Perform authorization with the payment provider.
        return new PaymentReceipt(orderId, true);
    }
}
```

Caller in the `order` module:

```java
package com.acme.shop.order;

import com.acme.shop.payment.api.PaymentOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentOperations paymentOperations;

    public OrderService(PaymentOperations paymentOperations) {
        this.paymentOperations = paymentOperations;
    }

    public void place(OrderId orderId) {
        paymentOperations.authorize(orderId);
    }
}
```

This is an illustrative example. To be observed as a module entry, `PaymentOperations` must be a Spring bean exposed in the `payment` module's API and the call must go through a Spring-managed invocation.

A span profile can record:

| Documentation field | Illustrative value |
| --- | --- |
| Module identifier | `payment` |
| Module name | `Payment` |
| Invocation type | `bean` |
| Module method | `authorize` |
| Caller module | `order` |
| Business purpose | Authorize payment for an order |
| Child spans to inspect | HTTP client to payment provider, database if applicable |

### 4.2. Event listener invocation

An event listener invocation occurs when a module receives an application event and a listener method executes. For example, the `inventory` module handles the `OrderCompleted` event:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryManagement {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update or release inventory according to business rules.
    }
}
```

In a trace, the `inventory` module entry span may be recorded with:
- `module.identifier` = `inventory`.
- `module.name` = `Inventory`.
- `module.invocation-type` = `event listener`.
- `module.method` = `on`.

When investigating an event listener, the method name `on` alone is not enough to identify the event type. Cross-check the listener signature, event class, publisher, and event publication record. If multiple listeners share the method name `on`, rely on module identifier, event type, and trace/log context to tell them apart.

### 4.3. Do not confuse invocation type with dependency type

The module graph and module entry spans describe two different layers:

| Concept | Example | Meaning |
| --- | --- | --- |
| Dependency type in module graph | `USES_COMPONENT` | Module has a dependency via a Spring component |
| Dependency type in module graph | `EVENT_LISTENER` | Module depends on another module via an event listener |
| Invocation type in span | `bean` | Specific runtime execution entering a bean API |
| Invocation type in span | `event listener` | Specific runtime execution entering a listener method |

Dependency type describes a **static architectural relationship** detected from code. Invocation type describes a **runtime execution path** of a module entry span. A module graph may show that `order` has a dependency on `payment`; a trace shows which bean invocation a specific request used to enter `payment`.

## 5. Trace examples and how to read them

### 5.1. Synchronous flow via bean API

```mermaid
sequenceDiagram
    participant HTTP as HTTP Controller
    participant O as order module
    participant P as payment module
    participant PG as Payment Gateway
    HTTP->>O: place(orderId)
    O->>P: PaymentOperations.authorize()
    Note over P: module.entry<br/>invocation-type=bean
    P->>PG: authorize request
    PG-->>P: authorization result
    P-->>O: PaymentReceipt
    O-->>HTTP: response
```

When reading the trace:
1. Locate the request's HTTP server span.
2. Locate the `order` module entry span if that entry point is instrumented.
3. Locate the `payment` span with `module.identifier=payment`.
4. Confirm `module.invocation-type` is `bean`.
5. Read `module.method` to identify the entry method.
6. Inspect child spans of `payment` to see whether time was spent in the HTTP client, database, or synchronous logic.

### 5.2. Event listener flow

```mermaid
sequenceDiagram
    participant O as order module
    participant EP as Event Publication
    participant I as inventory module
    participant DB as Inventory DB
    O->>EP: publish OrderCompleted
    EP->>I: invoke listener
    Note over I: module.entry<br/>invocation-type=event listener
    I->>DB: update stock
    DB-->>I: commit result
    I-->>EP: listener returns
```

When reading the trace:
1. Identify which module published the event.
2. Identify which module owns the listener.
3. Verify the invocation type is `event listener`.
4. Cross-check the listener method and event type.
5. Inspect database or downstream call spans inside the listener.
6. If the listener is asynchronous, inspect trace context and event publication status to understand the full processing outcome.

### 5.3. Abbreviated span tree examples

```text
Trace: HTTP POST /orders
└── order / place
    └── payment / authorize
        attributes:
          module.identifier = payment
          module.name = Payment
          module.invocation-type = bean
          module.method = authorize
        ├── HTTP client / POST payment-provider
        └── database / insert payment-record
```

Separate listener example:

```text
Trace: OrderCompleted event
└── inventory / on
    attributes:
      module.identifier = inventory
      module.name = Inventory
      module.invocation-type = event listener
      module.method = on
    └── database / update stock
```

Actual span names depend on the observation convention and tracing backend. When writing runbooks, prefer documenting stable attributes alongside the span names observed in your deployment environment. Do not treat the examples above as mandatory span names.

## 6. Writing operational documentation for each module entry span

A span profile should describe both business semantics and technical lookup instructions. You can use the following template in runbooks, operational catalogs, or module documentation pages.

### 6.1. Profile template

| Field | Content to record |
| --- | --- |
| Module identifier | Exact technical identifier from the span |
| Module display name | Display name of the module |
| Entry point | Bean API or event listener |
| Invocation type | `bean` or `event listener` per actual trace |
| Method | Value of `module.method` |
| Caller / publisher | Module or component initiating the call |
| Event type | Required if invocation is an event listener |
| Business purpose | Business purpose of the entry point |
| Expected parent | Which HTTP, message, scheduler, or module span |
| Expected child spans | Database, HTTP client, messaging, or child module spans |
| Success signal | Expected business outcome or publication status |
| Failure signal | Error status, exception category, or failed publication |
| Dashboard / trace query | Dashboard link and how to filter by module attributes |
| Owner | Team responsible for operating the module |

### 6.2. Illustrative profile: Payment bean entry

```text
Module: payment
Display name: Payment
Entry kind: Spring bean API
Invocation type: bean
Method: authorize
Caller module: order
Business purpose: Authorize payment for an order
Expected parent: order module entry span
Expected child spans:
  - HTTP client call to payment provider
  - database write for payment attempt
Success:
  - payment authorization result accepted
Failure:
  - provider timeout / provider rejection / database error
Trace filters:
  - module.identifier = payment
  - module.invocation-type = bean
Owner: Payment team
```

### 6.3. Illustrative profile: Inventory event listener

```text
Module: inventory
Display name: Inventory
Entry kind: Application module listener
Invocation type: event listener
Method: on
Event type: OrderCompleted
Publisher module: order
Business purpose: Update inventory after order completion
Expected parent: event publication / event processing context
Expected child spans:
  - inventory database update
  - optional warehouse API call
Success:
  - listener completes and publication is marked completed
Failure:
  - listener exception / publication remains failed or incomplete
Trace filters:
  - module.identifier = inventory
  - module.invocation-type = event listener
Owner: Inventory team
```

These are sample profiles. In a real system, replace event types, parent spans, child spans, owners, and success/failure criteria with your application's actual data. Do not document a dependency as mandatory if the module has a fallback or alternative processing flow.

## 7. Configuring observability support

### 7.1. Using the Spring Modulith Insight starter

For projects wanting to enable both module actuator and observability support, add the Insight starter:

```groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

Use the Spring Modulith BOM to manage versions compatible with Spring Boot. The Insight starter includes Actuator and module observability support. The application still needs appropriate tracing/exporter dependencies to send Micrometer spans to backends such as OpenTelemetry Collector, Zipkin, or Grafana Tempo.

If you only need module entry spans without Actuator, you can declare:

```groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-observability-core"
}
```

There is no need to declare both if the Insight starter already brings observability core into the dependency graph.

### 7.2. Configuring conventions

Spring Modulith uses `ModulithObservationConvention` to create observation names and key values. Applications can provide a custom convention bean when customizing metadata:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration
class ObservabilityConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new CustomModulithObservationConvention();
    }
}
```

`CustomModulithObservationConvention` is an application-implemented class. This is the extension point for standardizing observations to internal conventions. When customizing:
- Retain the module attributes needed for operations.
- Do not remove `module.identifier` if dashboards and trace filters rely on it.
- Keep `module.invocation-type` to distinguish beans from event listeners.
- Do not add sensitive data to span attributes.
- Avoid turning methods, user IDs, or request IDs into metric dimensions.

If you only need to attach extra trace context, prefer an appropriate convention rather than creating a custom span that duplicates the module entry span.

### 7.3. Verifying module spans in the backend

After enabling the dependency and tracing exporter:
1. Call a module's API bean from another module.
2. Publish a domain event with a listener in another module.
3. Find the corresponding trace in the backend.
4. Confirm module entry spans appear.
5. Check the four span attributes.
6. Confirm child spans inside the module carry `module.identifier` if the observation filter is propagating that attribute.

Spring Modulith provides `ModuleIdentifierPassingObservationFilter` to propagate `module.identifier` from parent observations to child observations. This enables tracing backends to group HTTP/database operations by the executing module.

## 8. Reading module spans in investigation workflows

### 8.1. Finding modules with high processing time

When a user reports a slow request:
1. Find the trace ID from logs or exemplars.
2. Open the trace and locate module entry spans.
3. Filter by `module.identifier` to find the relevant module.
4. Read `module.invocation-type` to determine whether the path was a bean or event listener.
5. Read `module.method` to identify the entry method.
6. Compare the module span's duration with its child spans.
7. Determine how much time was spent in module logic versus external dependencies.

Do not conclude a module is slow solely because its module span has a large duration. The span may include wait time for child spans, locks, transactions, or synchronous processing within the module. Inspect the span tree and timeline before concluding.

### 8.2. Investigating failed event listeners

If an event listener fails:
- Locate spans with `module.invocation-type` equal to `event listener`.
- Identify the module identifier and listener method.
- Cross-check the event type from the listener signature or event publication record.
- Check error status and exceptions.
- Check event publication status if the application uses the Event Publication Registry.
- Verify whether retries/resubmissions created a new processing attempt.

The module span indicates that the listener invocation was observed; the Event Publication Registry indicates the persisted publication state. These two sources complement each other. Do not infer that a publication completed solely because a span finished.

### 8.3. Investigating failed bean invocations

If a bean call fails:
- Identify the caller module and target module.
- Verify `module.invocation-type` is `bean`.
- Identify the method via `module.method`.
- Check the span status and failing child spans.
- Compare against static dependencies in the module graph.
- Check for contract/API changes if errors started after a deployment.

A successful bean invocation does not prove the entire module is healthy; it only confirms that the specific call completed according to the recorded trace status.

## 9. Limitations when reading spans and invocation types

### 9.1. Spans are not the module graph

The module graph is a static dependency model detected from packages, beans, and event listeners. A module span is a runtime record of a single entry into a module. A dependency present in the module graph might not be invoked in the trace being viewed; a trace only shows execution paths that actually ran and were recorded.

### 9.2. Not every method gets a module span

Instrumentation focuses on Spring components belonging to a module's API. Internal methods, private methods, or helper methods do not automatically produce separate module entry spans. To measure a specific internal operation, add dedicated application instrumentation or rely on child spans from libraries.

### 9.3. Asynchronous and reactive execution

For asynchronous event listeners, distinguish when an event is published from when the listener actually executes. The listener may run on a different thread or in a separate transaction. Check trace context propagation and event publication status when a trace appears split.

For methods returning publishers like `Mono` or `Flux`, do not assume the span automatically covers the entire reactive processing duration. The moment a method returns a publisher can differ from when the pipeline is subscribed to and terminates. Check the specific integration/version and use reactive-aware instrumentation if full lifecycle measurement is required.

### 9.4. Invocation type is not business outcome

`bean` only tells you a call entered a bean API. `event listener` only tells you a call entered a listener method. Neither confirms business success. Inspect the span status, exceptions, business result, and corresponding publication status.

### 9.5. Do not use module.method as a metric label

`module.method` is a high-cardinality key. Use it in trace search or span details. For metrics, prefer module identifier, invocation type, service, or dimensions with a bounded value set. Do not put request IDs, order IDs, emails, or customer IDs into metric labels.

## 10. Troubleshooting module spans and invocation types

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| No module entry span | Missing observability dependency or component not in module API | Check Insight/observability core, API packages, and Spring beans |
| Only HTTP span, no module span | Call did not pass through an instrumented API component | Check whether caller invoked public module API or accessed an internal class |
| Span has module identifier but lacks module name | Convention or exporter did not retain all attributes | Check ObservationConvention and span attributes before/after export |
| Invocation type is `bean` when `event listener` was expected | Method not recognized as listener invocation or bean method called directly | Check listener annotation and actual call path |
| Invocation type is `event listener` but unclear which event | Span attributes do not include event type | Check listener signature, publisher logs, and event publication record |
| `module.method` does not appear | High-cardinality attributes filtered by backend or dropped by exporter | Check raw span attributes and exporter configuration |
| Child span lacks module identifier | Observation filter inactive or context broken | Check `ModuleIdentifierPassingObservationFilter`, observation nesting, and async context propagation |
| Module span duration is very short | Method returned a publisher/future before work finished or span only wraps synchronous part | Check subscription/terminal signals and reactive instrumentation |
| Trace lacks expected parent | Context propagation lost or work ran in a new subscription/trace | Check trace context across executors, Reactor, or event handoffs |
| Span finished but event remains pending | Span lifecycle does not equal Event Publication Registry completion | Check publication status and listener transaction |
| Multiple similar spans appear | Multiple API entry points called or custom instrumentation creates duplicate spans | Check call graph and convention/custom observations |
| Dashboard filter cannot find module | Used display name instead of technical identifier or wrong label key | Use exact `module.identifier` and inspect raw spans |

## 11. Runbook for inspecting a module entry span

When receiving a trace to investigate, follow this procedure.

### Step 1: Identify the trace

- Record trace ID, service, environment, and timestamp.
- Confirm the trace falls within retention.
- Identify the request or event that initiated the trace.

### Step 2: Locate the module entry

- Find the span with the corresponding `module.identifier`.
- Record `module.name`.
- Record `module.invocation-type`.
- Record `module.method`.

### Step 3: Determine the invocation path

If invocation type is `bean`:
- Identify the caller module.
- Identify the invoked API bean.
- Inspect parent span and downstream spans.

If invocation type is `event listener`:
- Identify the event type.
- Identify the publisher module.
- Identify the listener method and publication status.
- Check async/transaction boundaries.

### Step 4: Inspect timing and errors

- Record start time, end time, and duration.
- Check span status and exceptions.
- Identify which child span consumed the most time.
- Compare against the module's baseline latency.

### Step 5: Conclude and update the profile

Record:
- Module and invocation type.
- Entry method.
- Caller or event publisher.
- Dependency causing slowness or failure.
- Reference trace ID.
- Recovery steps and responsible team.
- Dashboards, alerts, or log queries to use next time.

Do not include sensitive data in runbook documents. A trace ID may be saved as an internal incident example if retention and access policies allow; for long-lived documentation, use anonymized trace IDs or synthetic examples.

## 12. Checklist for documenting module spans

Before adding a module span to operational documentation, verify:

- [ ] Module identifier and display name match the actual module.
- [ ] Entry point is exposed in the module's API.
- [ ] Invocation type is recorded accurately per the trace backend.
- [ ] Method name matches the executed method.
- [ ] For event listeners, event type and publisher are documented.
- [ ] Expected parent span and child spans are confirmed with a real trace.
- [ ] Error status and publication status are interpreted separately.
- [ ] High-cardinality method attribute is not used as a metric label.
- [ ] No sensitive data is placed into span attributes.
- [ ] Dashboard filters and runbook queries use the exact keys.
- [ ] Documentation specifies the verified Spring Modulith/Spring Boot versions.

## 13. Hands-on exercise

An application has three modules: `order`, `payment`, and `inventory`. A trace for an order placement request contains these spans:
- HTTP server span for `POST /orders`.
- Module span with `module.identifier=payment`, `module.name=Payment`, `module.invocation-type=bean`, `module.method=authorize`.
- HTTP client span calling the payment gateway.
- Afterward, an `OrderCompleted` event is published.
- Another module span with `module.identifier=inventory`, `module.invocation-type=event listener`, `module.method=on`.
- Database span inside the inventory listener.

**Tasks**

1. Write an operational profile for the `payment` module span.
2. Write an operational profile for the `inventory` module span.
3. Explain why the two module spans have different invocation types.
4. Identify which attributes are appropriate for module filtering and which attribute has high cardinality.
5. List checks to perform if the `payment` span has a duration of 1.5 seconds while its HTTP client child span is only 200 ms.
6. List checks to perform if the `inventory` listener span finishes but the event publication is still not completed.
7. Explain why the module graph shows a dependency between `order` and `inventory`, yet a trace for another request might not show an `inventory` span.

**Answer hints**

1. `payment` has technical identifier `payment`, display name `Payment`, invocation type `bean`, and method `authorize`. Caller is `order`; the key child span is the HTTP client to the payment gateway.
2. `inventory` has identifier `inventory`, invocation type `event listener`, and method `on`. Event type is `OrderCompleted`, publisher is `order`; child span is the database update.
3. `payment` is invoked directly via a Spring bean API; `inventory` is invoked via an application event listener.
4. Use `module.identifier`, `module.name`, and `module.invocation-type` for filtering. `module.method` is a high-cardinality key, so use it in trace search rather than metric labels.
5. Check synchronous logic outside the HTTP child span, transactions, locks, schedulers, retries, or other wait intervals inside the module span.
6. Check listener exceptions, transaction commit, publication registry, PROCESSING/FAILED states, and retry/resubmission mechanisms.
7. The module graph describes static dependencies; `inventory` only appears in a trace when that execution path actually publishes the event and the listener is invoked.

## 14. Key takeaways

**A module entry span is runtime evidence of a call entering an application module's API.** The four attributes to document are `module.identifier`, `module.name`, `module.invocation-type`, and `module.method`. Invocation type distinguishes `bean` from `event listener`; method identifies the concrete entry point.

When writing operational documentation, record the module, entry method, caller or event publisher, parent/child spans, success/failure signals, and how to query traces. Use low-cardinality attributes for filtering and aggregation; keep `module.method` in trace details since it is a high-cardinality key. Distinguish the module graph from runtime traces, and distinguish span completion from business outcomes or event publication completion.

## References

1. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): observability support, module entry spans, tag keys, and event metrics.
2. [Spring Modulith – ObservedModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html): identifying module, display name, invoked method, and event listener invocation.
3. [Spring Modulith – ModulithObservations.LowKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): low-cardinality observation keys.
4. [Spring Modulith – ModulithObservations.HighKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): high-cardinality key `module.method`.
5. [Spring Modulith – Observability Support Package](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/package-summary.html): ModuleEntryInterceptor, ModuleObservabilityBeanPostProcessor, and ModuleIdentifierPassingObservationFilter.
6. [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): ApplicationModuleListener, Event Publication Registry, and publication lifecycle.
7. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation, Micrometer Tracing, and tracing backend integration.
