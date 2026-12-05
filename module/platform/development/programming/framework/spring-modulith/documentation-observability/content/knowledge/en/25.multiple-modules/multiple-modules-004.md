# Reading Dependency Types from Graphs and Spans

> **Chapter:** Multiple Modules
> **Scope:** Spring Modulith Documentation & Observability — reading relationships between application modules from diagrams, Actuator JSON, and execution traces via Micrometer Tracing in a Spring Boot application.

## 1. Problem Statement: Two Views of the Same System

A Spring Boot application can contain multiple **application modules** such as **orders**, **payments**, **inventory**, and **notifications**. Spring Modulith identifies module boundaries, analyzes dependencies across Java types, generates diagrams, and exposes metadata through Actuator. At runtime, Spring Modulith observability can record calls entering module APIs as **Micrometer spans**, alongside event metrics.

To tell whether an application adheres to its architecture, two kinds of evidence must be placed side by side:

- **Static graph (design-time/metadata):** how module A references types from module B, and what **dependency type** each edge carries. The graph is derived from code structure and module-detection configuration.
- **Dynamic spans (runtime):** which specific call or event listener was observed at runtime, when it ran, how long it took, and which trace it belonged to.

Two distinct questions:

1. **Graph:** "Does Notifications depend on Orders because it registers a listener for an event from Orders or because it injects an Orders bean?"
2. **Trace:** "In the order-processing request that just occurred, did the call to Payments execute; did the Notifications listener run, and did the trace stay connected across asynchronous processing?"

**Never conclude that a graph edge proves a call occurred, or that a missing span means no dependency exists.** Sampling, proxies, instrumentation, async flows, and test scope all influence what traces display.

### Expected Outcomes

After this lesson, you will be able to read edge directions, identify **DEFAULT**, **USES_COMPONENT**, and **EVENT_LISTENER**, cross-check the graph with spans tagged **module.invocation-type**, spot unintended coupling, and design verification using tests, Actuator, metrics, tracing, and context propagation.

## 2. Reading Edge Direction in the Dependency Graph

An edge **A → B** in the dependency graph means **code in A depends on types or APIs provided by B**; A is the **source**, and B is the **target**. This arrow is **not automatically the flow direction of requests, events, or business data**.

Example:

~~~mermaid
flowchart LR
    O["orders"] -->|"USES_COMPONENT: bean call"| P["payments"]
    N["notifications"] -->|"EVENT_LISTENER: uses OrderCompleted type"| O
    O -.->|"runtime: publishes OrderCompleted"| N
~~~

Explanation:

- **orders → payments:** Orders injects/calls a Spring bean API from Payments; this static dependency direction also typically matches the synchronous call direction.
- **notifications → orders:** Notifications has a listener accepting the **OrderCompleted** event type published in Orders's API; this is a Java type reference direction from the listener to where the event is defined.
- **orders ⇢ notifications:** At runtime, Orders publishes the event and Notifications handles it. **Runtime event flow can run opposite to the EVENT_LISTENER edge** because static dependency tracks that the **listener** must know the event definition, not that the **publisher** must know the subscriber.

Keep three concepts separate when reading: **source-code dependencies**, **bean initialization dependencies**, and **actual runtime interactions in a trace**.

## 3. Key DependencyType Values

In the Java API, the enum **org.springframework.modulith.core.DependencyType** represents the type of dependency between application modules. Common values:

| Dependency type | Meaning in the graph | Cue in source code | Can it be inferred from spans? |
| --- | --- | --- | --- |
| **DEFAULT** | Ordinary reference to a type owned by another module. | Type used in a signature, field, or code reference not classified as a bean dependency or event listener. | **Not directly.** No span is created merely because Java uses a DTO or enum. |
| **USES_COMPONENT** | Depends on a Spring component/bean from another module; the target module may need to be bootstrapped to run the source module. | Constructor injection, service/repository dependency, or Spring-managed API usage. | Calls may appear when the module entry point is instrumented and the request is sampled. |
| **EVENT_LISTENER** | Source module declares a listener for an event defined by the target module. | **@EventListener**, **@TransactionalEventListener**, **@ApplicationModuleListener**, or listener mechanisms recognized by Spring Modulith. | Can appear as **module.invocation-type = event listener**, but only if the listener is actually instrumented and executes. |
| **ENTITY** | The Java enum also includes a value representing references to another module's entity. | One module directly uses an entity type belonging to another module. | Does not automatically create spans; inspect the API and metadata output for your exact version. |

**Version and format note:** The Javadoc of **DependencyType** includes the **ENTITY** constant, whereas documentation for **/actuator/modulith** specifically lists three values—**DEFAULT**, **USES_COMPONENT**, and **EVENT_LISTENER**—in the **dependencies[].types** field. Do not force every JSON artifact to contain **ENTITY**; inspect the exact Spring Modulith version and live output you are running.

### A Single Edge Can Carry Multiple Types

If the **billing** module both injects a service from **orders** and listens to an event defined in **orders**, the JSON can combine them into **one edge billing → orders** with:

~~~json
{
  "target": "orders",
  "types": ["EVENT_LISTENER", "USES_COMPONENT"]
}
~~~

**types is an array**, not a single string; it indicates that multiple dependency kinds coexist between two modules. To eliminate coupling, examine **every reason** creating the edge. Switching a bean call to an event may remove **USES_COMPONENT**, while **EVENT_LISTENER** remains.

### Instrumentation Labels Are Not Dependency Types

In traces, **module.invocation-type** can take the value **bean** or **event listener**. That label describes the **observed module entry point**, not the DependencyType enum. Seeing **bean** in a span indicates a call wrapped by instrumentation; it does not prove that one exact **USES_COMPONENT** edge appears in the JSON or graph.

## 4. Reading the Graph via Spring Modulith Actuator

Spring Modulith provides **/actuator/modulith** to expose module metadata at runtime. For Actuator support, declare a starter that includes both Actuator and observability:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

Use the Spring Modulith BOM or a compatible Spring Boot dependency management setup to align versions. If you only need the graph via Actuator, you can combine **spring-modulith-actuator** with **spring-boot-starter-actuator**; if you only need instrumentation, use the observability module matching that release branch.

For **internal development** environments, you can configure:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health, info, modulith
  tracing:
    sampling:
      probability: 1.0 # Only set 100% in experimental/test environments.
~~~

Exposure is separate from endpoint registration: you need the dependency, management endpoint configuration, and appropriate access controls. **Never publicly expose a production system's module map or metadata**; restrict Actuator via security, management networks, or an internal management port.

Send a request to the running application:

~~~http
GET /actuator/modulith
~~~

An **illustrative** response with example modules and names:

~~~json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.acme.shop.orders",
    "dependencies": [
      {
        "target": "payments",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payments": {
    "displayName": "Payments",
    "basePackage": "com.acme.shop.payments",
    "dependencies": []
  },
  "notifications": {
    "displayName": "Notifications",
    "basePackage": "com.acme.shop.notifications",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
~~~

How to read it accurately:

| JSONPath or field | Interpretation |
| --- | --- |
| **$.orders** | Module with technical name/identifier **orders**. |
| **$.orders.displayName** | Human-readable display name for documentation; may differ from the identifier. |
| **$.orders.basePackage** | Base package defining the module's scope. |
| **$.orders.dependencies[]** | Outgoing dependencies **from** Orders. |
| **$.orders.dependencies[0].target** | Module referenced by Orders, here **payments**. |
| **$.orders.dependencies[0].types[]** | Dependency types between Orders and Payments; here **USES_COMPONENT**. |
| **$.notifications.dependencies[0]** | Notifications depends on Orders; **never** read this as Orders depending on Notifications. |

In structures with **nested modules**, metadata may also include **parent** and **nested** fields. Do not equate a nested module with any arbitrary subpackage without verifying module detection rules.

### Finding Edges of Interest with Command-Line Tools

If **jq** is installed, you can inspect manually:

~~~bash
curl -s http://localhost:8080/actuator/modulith |
  jq '.orders.dependencies[] | {target, types}'
~~~

Or scan all **USES_COMPONENT** edges:

~~~bash
curl -s http://localhost:8080/actuator/modulith |
  jq 'to_entries[] | .key as $source |
      .value.dependencies[]? |
      select(.types | index("USES_COMPONENT")) |
      {source: $source, target: .target, types: .types}'
~~~

These commands only inspect **current graph metadata**; they do not verify that a call happened or measure interaction duration.

## 5. Reading the Graph from ApplicationModules and Documenter

### 5.1. Generating Module Diagrams

In test/documentation tasks, **ApplicationModules** analyzes the static model and **Documenter** generates C4/UML Component diagrams, Module Canvases, and reference files:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;

class ModuleGraphDocumentationTests {

    @Test
    void writeModuleGraphs() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify(); // Detect boundary violations and cycles.

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();

        // Example selecting only bean and listener relationships.
        new Documenter(modules).writeModulesAsPlantUml(
                DiagramOptions.defaults().withDependencyTypes(
                        DependencyType.USES_COMPONENT,
                        DependencyType.EVENT_LISTENER));
    }
}
~~~

**ShopApplication** is the **@SpringBootApplication** class of the hypothetical project. This example requires Spring Modulith core, docs, and JUnit on the test classpath. By default, **Documenter** writes generated files under **spring-modulith-docs** in the build output directory; when writing multiple diagrams that would share the default filename, specify distinct output filenames via **DiagramOptions.withTargetFileName(...)** if you want to keep both versions.

**writeModulesAsPlantUml()** creates the overall diagram; **writeIndividualModulesAsPlantUml()** shows each module and its direct dependencies. **DiagramOptions.withDependencyTypes(...)** filters which relationship types are drawn. **Not seeing an edge in a filtered diagram does not mean the full graph lacks that edge.**

PlantUML diagrams are one **view** of ApplicationModules. Routing, labels, or line styles depend on the renderer/style; when auditing exact dependency types, rely on JSON metadata or the DependencyType API rather than guessing from arrow colors or lengths.

### 5.2. Querying Individual Dependencies via the Java API

Each **ApplicationModuleDependency** provides **getDependencyType()**, **getSourceType()**, **getTargetType()**, and **getTargetModule()**. You can print edges at the **Java type level** before collapsing them into module pairs:

~~~java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModuleDependency;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

class DependencyInspection {

    static void printEdges() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        for (ApplicationModule source : modules) {
            for (ApplicationModuleDependency edge :
                    source.getDirectDependencies(modules).stream().toList()) {

                System.out.printf(
                        "%s -> %s | %s | %s -> %s%n",
                        source.getIdentifier(),
                        edge.getTargetModule().getIdentifier(),
                        edge.getDependencyType(),
                        edge.getSourceType().getName(),
                        edge.getTargetType().getName());
            }
        }
    }

    static void printBeanDependencies() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        for (ApplicationModule source : modules) {
            source.getDirectDependencies(
                    modules, DependencyType.USES_COMPONENT)
                    .stream()
                    .forEach(edge -> System.out.printf(
                            "%s -> %s%n",
                            source.getIdentifier(),
                            edge.getTargetModule().getIdentifier()));
        }
    }
}
~~~

The example above uses Java with **Stream.toList()** (Java 16+; newer Spring Boot/Spring Modulith releases typically run on compatible JDKs). When reporting, group by **source module**, **target module**, and **DependencyType**, and only then count concrete types: multiple Java references between the same two modules may still appear as **one module-level edge**.

Distinguish:

- **getDirectDependencies(...)**: direct relationships only, suitable for explaining why an edge exists in the graph.
- **getAllDependencies(...)**: includes transitive relationships; A depending on B and B depending on C **does not mean A directly imports anything from C**.
- **withType(DependencyType)** or passing types to dependency query methods: filters results by type; it does **not** alter the underlying architecture.

## 6. What Evidence Do Spans Give Us?

Spring Modulith observability can create spans when calls enter Spring components in a module's API or an instrumented event listener. These spans integrate with the **Micrometer Observation/Tracing** ecosystem and are exported to trace systems (such as Zipkin or Tempo via OpenTelemetry), depending on configuration.

Spring Modulith documentation lists the tags on a **Module Entry Span**:

| Tag | How to read it |
| --- | --- |
| **module.identifier** | Technical identifier of the module containing the observed entry point. |
| **module.name** | Display name of that module. |
| **module.method** | Method executed at the module entry point. |
| **module.invocation-type** | Observed invocation kind: **bean** or **event listener**. |

**There is no standard required tag named dependency.type in the list above.** Do not write trace queries assuming a span automatically carries **DEFAULT**, **USES_COMPONENT**, or **EVENT_LISTENER**.

### Synchronous Trace Example

Suppose an HTTP request hits **orders**, and Orders calls the Payments API. In your tracing tool, you might see an **illustrative** structure like this:

~~~text
HTTP POST /orders/42/complete   [trace T1]
  └── module: orders
      tags:
        module.identifier=orders
        module.invocation-type=bean
        module.method=complete
      └── module: payments
          tags:
            module.identifier=payments
            module.invocation-type=bean
            module.method=capture
~~~

At this point:

1. **The graph** shows an edge **orders → payments**, which may be classified as **USES_COMPONENT**.
2. **The span** confirms that in **one recorded run**, Orders went through the Payments entry point; you can inspect start time, duration, errors, and parent/child linkage.
3. **Combining them** strengthens the hypothesis that the bean relationship is actively used. To confirm the *exact* edge type, still verify via the graph/API and source code.

Spans only appear when matching instrumentation is enabled, the call passes through an instrumented boundary, and the trace is sampled. Internal calls within the same bean, unproxied methods, reflective access, or a module outside scan scope may not produce expected spans.

### Event Listener Example and Relationship Direction

Scenario where Orders publishes **OrderCompleted** and Notifications handles it:

~~~text
Static graph: notifications -> orders [EVENT_LISTENER]

Business flow: orders (publish OrderCompleted)
                 -> notifications (handle event)

Listener span may contain:
  module.identifier=notifications
  module.invocation-type=event listener
  module.method=on
~~~

Two distinct conclusions:

- **EVENT_LISTENER in the graph** proves the listener has a static dependency on an event exposed by another module.
- **event listener in the span** proves the listener ran in an instrumented trace sample; it does not tell you whether business processing succeeded cleanly, whether the event was durably persisted, or whether every publish was delivered.

With an asynchronous post-commit listener, the Notifications portion **may sit in a separate trace** or be linked differently depending on context propagation. Never require every listener to appear as a direct **child span** of the HTTP span across every configuration.

## 7. Full Example with Three Modules

Suppose the **com.acme.shop** application has three default modules as direct packages under the root package:

~~~text
com.acme.shop
  ShopApplication
  orders
    OrderService
    OrderCompleted
  payments
    PaymentOperations
    PaymentService
  notifications
    ReceiptListener
~~~

### 7.1. Orders Calls a Payments Bean and Publishes an Event

Define the API in **payments**:

~~~java
package com.acme.shop.payments;

import java.util.UUID;

public interface PaymentOperations {
    void capture(UUID orderId);
}
~~~

Implementation bean in the same module:

~~~java
package com.acme.shop.payments;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class PaymentService implements PaymentOperations {
    @Override
    public void capture(UUID orderId) {
        // Actual payment capture operation of the application.
    }
}
~~~

Event exposed from the **orders** API package:

~~~java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {
}
~~~

A service in Orders calls Payments, then publishes the event:

~~~java
package com.acme.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.acme.shop.payments.PaymentOperations;

@Service
class OrderService {

    private final PaymentOperations payments;
    private final ApplicationEventPublisher events;

    OrderService(PaymentOperations payments,
                 ApplicationEventPublisher events) {
        this.payments = payments;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        payments.capture(orderId);
        events.publishEvent(new OrderCompleted(orderId));
    }
}
~~~

### 7.2. Notifications Listens for OrderCompleted

~~~java
package com.acme.shop.notifications;

import com.acme.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReceiptListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Send order notification with real retry/idempotency handling.
    }
}
~~~

**@ApplicationModuleListener** combines the semantics of **@Async**, **@TransactionalEventListener**, and a dedicated transaction; when proper async/transaction infrastructure is configured, the listener typically executes after the publishing transaction commits. Combine it with the **Event Publication Registry** to persist and track publications for failure recovery. This decouples transactions; it **does not guarantee exactly-once delivery**—real listeners still require idempotency.

### 7.3. Predicting and Cross-Checking Evidence

| Evidence | Expected | How to verify |
| --- | --- | --- |
| Orders graph | **orders → payments**, with **USES_COMPONENT**. | Actuator JSON or ApplicationModules API. |
| Notifications graph | **notifications → orders**, with **EVENT_LISTENER**. | **OrderCompleted** type and listener annotation. |
| Successful HTTP trace | Orders and Payments entry points may produce **bean** spans. | Tracing backend; check trace ID and module.identifier. |
| Event listener executed | Notifications entry point may produce an **event listener** span. | Trigger a real event, wait for listener completion, and locate the span. |
| Event metrics | Counter for events published by Orders increments. | Micrometer metrics, paired with logs or registry when confirming listener success. |
| Architecture verification | No dependency cycles or illegal internal package access. | **ApplicationModules.verify()**. |

Never infer that **orders → notifications** must exist as a Java dependency: Orders merely publishes an event without referencing **ReceiptListener**. That is the central benefit of event-driven module design.

## 8. Step-by-Step Procedure to Compare Graph and Traces

When investigating a suspicious trace, follow this cross-check procedure:

1. **Identify the true module:** use the span's **module.identifier**, then look up the matching key in Actuator JSON. Do not join on **displayName** in case names collide or friendly names change.
2. **Align versions/timestamps:** which application version produced the graph? Which build/deployment produced the span? Do not draw conclusions if the two pieces of evidence come from different versions.
3. **Check event direction:** for a bean call A → B, check **A.dependencies[].target = B**. For an event from A to listener B, check **B.dependencies[].target = A** with type **EVENT_LISTENER** first.
4. **Read the entire types array:** if you see **[EVENT_LISTENER, USES_COMPONENT]**, do not dismiss bean coupling just because the current trace only shows a listener.
5. **Inspect actual entry points:** read **module.invocation-type**, **module.method**, parent span, duration, and status/error; use them to verify runtime flow, **not to assign DependencyType directly**.
6. **Assess coverage:** check sampling, actuator exposure, tracing backend, async wait windows, proxies/instrumentation, and context propagation. "No span found" is inconclusive until these factors are checked.
7. **Return to source and tests:** locate the corresponding constructor injection or listener declaration; run **verify()** and tests reproducing the behavior that triggered the trace.

### Quick Diagnostic Table

| Graph | Span | Reasonable interpretation | What to check next |
| --- | --- | --- | --- |
| A → B **USES_COMPONENT** | **bean span** for B appears under A's work | Evidence that the bean dependency is exercised on this path. | Matching version, parent/child, call site, and duration. |
| A → B **USES_COMPONENT** | B does not appear | Inconclusive; the call may not have executed or was omitted. | Code branches, sampling, instrumentation, test inputs. |
| B → A **EVENT_LISTENER** | **event listener span** in B after A publishes | The event flow reached the listener in this observation. | Event validation, async behavior, errors, and registry publication. |
| B → A **EVENT_LISTENER** | Listener appears in a separate trace | Can happen across an async boundary or without context propagation. | Executor, propagator, baggage, sampling, and trace links. |
| **DEFAULT** edge | No span | Normal when only types/DTOs are shared. | Audit type sharing and module boundaries. |
| Trace includes module B | No A → B edge in graph | Could be framework/event flow, a filtered graph, or a different deployment. | Remove filters; check listener direction; inspect source code. |
| Graph has **[USES_COMPONENT, EVENT_LISTENER]** | Only **bean span** appears | Both dependency kinds exist in code even though this run only exercised one. | Source code and missing event-trigger conditions. |

## 9. Observability: Metrics, Tracing, and Context Propagation

### 9.1. Truly Enabling Tracing

The **spring-modulith-starter-insight** artifact provides Modulith Actuator and observability support, yet seeing spans in Zipkin/Tempo/Grafana also requires configuring a **Micrometer Tracing bridge** (e.g., OpenTelemetry or Brave) and a compatible **exporter** per your Spring Boot version's documentation. Adding the starter alone **does not guarantee traces appear** externally.

In test environments:

- Configure high sampling to capture flows under analysis; production uses rates balanced for cost and observability goals.
- Trigger requests with easily searchable inputs via a **safely handled correlation ID**.
- Query traces containing the target module's **module.identifier** and inspect **module.invocation-type** tags.
- Analyze **bean span** latencies and errors, then inspect event listeners separately if workflows are asynchronous.

Never put arbitrary orderIds, tokens, emails, or payloads into **metric tags**: they create high cardinality or leak sensitive data. When detailed correlation is needed, use logs/traces governed by appropriate security and retention policies.

### 9.2. Event Metrics Do Not Replace Delivery Metrics

Spring Modulith documentation describes these counters:

- **module.events.published**: aggregate count of event publications.
- **module.events.published.{moduleIdentifier}.{simpleEventTypeName}**: per-event-type metric.

For example, an increasing count of **OrderCompleted** published from Orders **does not prove** Notifications successfully sent notifications. End-to-end evaluation also requires **Event Publication Registry** states (if used), listener latencies, errors, and retry data. For asynchronous workflows, monitor publication backlog, failed/overdue records, and processing durations alongside published counters.

### 9.3. Context Propagation Across @Async and Event Listeners

A request typically carries **trace context** on its executing thread. When an event runs on another thread or after transaction commit, context is not preserved automatically in all setups. The outcome can look like:

~~~text
Trace T-100:
  HTTP POST /orders
    -> orders.complete
       -> payments.capture

Trace T-101:
  notifications.on(OrderCompleted)
~~~

That **does not prove two independent business requests occurred**. Both can originate from the same event with disconnected traces. Check:

1. **TaskExecutor**, **@Async**, and propagator configuration supported by Spring Boot/Micrometer.
2. **Micrometer Context Propagation** or **TaskDecorator/ContextSnapshot** on the executor if the project propagates context manually. Exact APIs depend on version.
3. Boundaries such as thread pools, schedulers, messaging brokers, Reactor, and post-commit listeners; each has its own propagation hooks.
4. How the trace backend represents **parent/child** vs. **span links**; an async event is not necessarily a direct synchronous child call.
5. Trace sampling effects: if the event was processed yet no span appears, inspect sampling rate and exporter before assuming event loss.

Never blindly propagate full **SecurityContext**, credentials, or personal data through arbitrary context. Propagation serves correlation and essential execution context, and still requires assessing lifecycle, access control, and thread-local cleanup.

## 10. Verifying Architecture and Testing Approaches

### 10.1. Checking Graph Invariants with Spring Modulith

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void architectureIsConsistent() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**verify()** checks module-level cycles, illegal access to internal packages (per module configuration), and **allowedDependencies** constraints when declared. It **does not prove** that listeners run, traces are sufficiently sampled, or all APIs are fast.

If using custom module detection (e.g., changing how modules are discovered), ensure **runtime** and **tests/documentation** use the exact same detection rules to avoid skewed graphs.

### 10.2. Targeted Relationship Tests

A thorough test suite covers these categories:

| Category | Test | Passing evidence |
| --- | --- | --- |
| **Static** | Assert module graph after package/constructor/annotation changes. | Dependency types are accurate; no boundary violations. |
| **Documentation** | Generate C4/UML via **Documenter**; diff diagrams against baseline. | New edges are justified; no surprise coupling. |
| **Actuator** | Fetch **/actuator/modulith** in a test build. | Identifiers, targets, and **types[]** match expectations. |
| **Bean call** | Execute **orders.complete()** through Payments. | Payment is invoked; when instrumentation is active, expected span appears. |
| **Event** | Commit an OrderCompleted event and wait for listener handling. | Event is received; inspect registry state and errors if applicable. |
| **Async propagation** | Run the listener on another thread. | Sufficient correlation exists to follow the flow; trace linkage is interpreted properly. |
| **Sampling failure** | Lower sampling or disable exporter in a dedicated test environment. | Business behavior remains correct; reports do not infer missing dependencies from absent spans. |

You can use **@ApplicationModuleTest** to bootstrap specific modules intentionally. The modes **STANDALONE**, **DIRECT_DEPENDENCIES**, and **ALL_DEPENDENCIES** clarify which modules require another module's beans during testing. Specifically, **USES_COMPONENT** typically affects whether beans must be bootstrapped or mocked; **EVENT_LISTENER** only indicates an event-type relationship and does not automatically require bootstrapping the publisher module to run the subscriber module.

### 10.3. Environment-Driven Discrepancies Between Graph and Traces

- **Graph differs between dev and production:** likely mismatched classpaths, test-only module detection overrides, stale build artifacts, or mismatched tooling versions.
- **Module has an API, yet no span appears:** the Spring bean may not be instrumented, requests bypass the public API, sampling is low, or proxies are bypassed.
- **Event published counter increments, listener does not run:** check whether the transaction committed, listener registration, async executor, listener exceptions, and the registry. With **@TransactionalEventListener**, events published outside a transaction behave differently unless fallback execution is configured; do not assume this is a graph bug.
- **Event listener span exists, yet business side effect fails:** the span proves the entry point ran; inspect span status/errors, transaction rollbacks, and business outcomes.
- **An event is processed multiple times:** idempotency is required; a single successful trace does not mean retry/delivery guarantees exactly-once execution.

## 11. Hands-On Exercise: Spotting Discrepancies Between Graph and Spans

The system reports:

~~~json
{
  "orders": {
    "dependencies": [
      {"target": "payments", "types": ["USES_COMPONENT"]}
    ]
  },
  "notifications": {
    "dependencies": [
      {"target": "orders", "types": ["EVENT_LISTENER", "DEFAULT"]}
    ]
  }
}
~~~

A trace after completing an order shows:

~~~text
Trace A:
  orders.complete   [module.invocation-type=bean]
    payments.capture [module.invocation-type=bean]

Trace B:
  notifications.on  [module.invocation-type=event listener]
~~~

Answer the following:

1. **Which module statically depends on Orders?** Why does that not mean Orders injects Notifications?
2. **What does Notifications → Orders having two types** mean? Why must you not read only the first element?
3. **Does Trace B being separate from Trace A** necessarily indicate broken context propagation or a business failure?
4. **If you remove injecting Payments in Orders**, which type is likely to disappear? How should you verify?
5. **If the Published counter increases without Trace B appearing**, what are three conditions to check before concluding the listener never ran?

**Answer hints:**

1. Notifications depends on Orders because it uses a type/event exposed by Orders. Runtime event direction is Orders publishing and Notifications receiving; Orders code does not need to know the listener class.
2. Both **EVENT_LISTENER** and **DEFAULT** are present. There may be an ordinary type reference outside the listener entry point; inspect **getSourceType()/getTargetType()** to trace the edge's origin.
3. No. An async listener can have its own trace, unlinked context, or a different link representation in the backend; inspect propagation settings and execution records.
4. **USES_COMPONENT** on Orders → Payments may disappear if it was the sole dependency, though you must re-check all source code, Actuator JSON, and **verify()**.
5. Check transaction/registry status, listener registration and errors, and sampling/exporter/async tracing. An incrementing publish counter does not mean the listener succeeded.

## 12. Principles to Keep When Analyzing Multiple Modules

- Edge **source → target** in the graph means **the source module depends on the target module**; never read it as runtime event flow direction.
- **DEFAULT**, **USES_COMPONENT**, and **EVENT_LISTENER** classify static dependencies; **ENTITY** also exists in the Java enum, so check your exact version and live JSON format.
- **module.invocation-type = bean/event listener** is a **runtime span** label, not a DependencyType constant.
- **types[]** can hold multiple values for the same module pair; always read the full array and drill down to Java-type-level dependencies when needed.
- **ApplicationModules/Documenter/Actuator** answer structure and boundaries; **traces/metrics/registry** answer what actually executed, could be measured, or failed.
- **Missing spans** require checking sampling, context propagation, instrumentation, and trigger coverage before inferring no interaction occurred.
- **ApplicationModules.verify()** is the static architecture gate; module tests, event tests, and tracing provide complementary operational evidence.

## Official References

1. [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html) — Documenter, C4/UML, Module Canvas, DiagramOptions.
2. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Actuator JSON, dependencies.types, module span tags, and event metrics.
3. [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html) — graph rules, API boundaries, allowedDependencies.
4. [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — @ApplicationModuleListener, async, transactions, publication registry.
5. [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html) — STANDALONE, DIRECT_DEPENDENCIES, ALL_DEPENDENCIES.
6. [DependencyType Javadoc](https://docs.spring.io/spring-modulith/docs/2.1.1/api/org/springframework/modulith/core/DependencyType.html) — DEFAULT, USES_COMPONENT, EVENT_LISTENER, ENTITY.
7. [ApplicationModuleDependency Javadoc](https://docs.spring.io/spring-modulith/docs/2.1.1/api/org/springframework/modulith/core/ApplicationModuleDependency.html) — getDependencyType(), getSourceType(), getTargetType().
8. [Documenter.DiagramOptions Javadoc](https://docs.spring.io/spring-modulith/docs/2.1.1/api/org/springframework/modulith/docs/Documenter.DiagramOptions.html) — withDependencyTypes(), withTargetFileName().
9. [Spring Boot — Actuator/Observability/Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — bridges/exporters, sampling, propagation.

Check **the exact Spring Boot and Spring Modulith versions locked in your dependency management** when implementing examples. APIs, instrumentation conditions, and artifact names vary across release lines; the goal of this lesson is to accurately interpret **graph dependency types** and **runtime span evidence**.
