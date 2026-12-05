# Comparing Runtime Topology Against Source Structure

## 1. Goal: Does the Designed Architecture Match the Running System?

In a Spring Boot application composed of multiple **application modules**, source-level diagrams show *which module is allowed to depend on which module*. Yet those diagrams leave key operational questions unanswered: which modules does a request actually traverse, which module processes an event flow, are there unexpected circular call paths, and does asynchronous processing preserve tracing context?

**Spring Modulith Documentation & Observability** combines two perspectives:

- **Source structure (static topology):** module boundaries, Java dependency relationships, exposed APIs, dependency rules, and module graph documentation analyzed from source code by Spring Modulith.
- **Runtime topology (observed topology):** interactions *that actually occurred and were observed* while the application ran, captured via Micrometer Observation, tracing, Actuator, metrics, event metadata, and contextual logs.

The goal of **Comparing Runtime Topology Against Source Structure** is to build a comparison map for *the same application version and the same scenario*, explaining discrepancies rather than rushing to assume both diagrams must look identical.

After this lesson, you will be able to:

1. Generate a module graph from Spring Modulith and verify boundaries with architecture tests.
2. Gather runtime evidence for synchronous calls, asynchronous events, and external interactions.
3. Normalize names, directions, and relationship types to compare both graphs meaningfully.
4. Distinguish architectural violations from valid paths that were simply untested or unrecorded.
5. Detect broken trace context, unexpectedly invoked modules, and observational blind spots.

**Scope:** an application module is a logical boundary inside **one** Spring Boot application; multiple modules do not automatically imply multiple processes, containers, or microservices. Seeing only a single Spring Boot service on a distributed APM map does not mean the application has only one application module.

## 2. Understanding Both Kinds of Graphs Correctly

A **source graph** has application modules as vertices, and a directed edge **A → B** means code in A references a component in B (such as importing a type or injecting a bean). A **runtime graph** has runtime-identified modules as vertices; an edge **A → B** means observed telemetry recorded an interaction from A to B during the inspection window.

Both kinds of edges can express different semantics:

| Relationship type | In source | In runtime | How to interpret when comparing |
| --- | --- | --- | --- |
| Synchronous Java call | Module A references B's API | An operation in A calls into B within a trace | Can be compared in the same direction A → B. |
| Event publishing and consumption | Handler in B **references the event type** exposed by A: usually B → A in the type-dependency graph | Publisher in A emits an event handled by B: flow A → B | Must distinguish **type dependency** from **event emission flow**; never compare the two arrows directly. |
| Calls to database, HTTP, broker | May show only a library or adapter dependency | Shows external resource spans/accesses | Classify as *module → external resource*; do not invent a new internal module. |
| Object creation, reflection, callbacks | May not appear as an edge under module analysis rules | Can produce runtime interactions | Check instrumentation points and data sources before concluding. |

The runtime graph is always **a subset of what the system ran and measured**. Absence of an edge in traces *does not prove* the call does not exist: a business branch may not have executed, sampling may have dropped the trace, or tooling may not instrument that path.

Conversely, an edge in the module graph indicates a *dependency present in code*, not proof that the dependency ran during the request under examination.

### Three Topology Layers to Keep in Their Right Place

~~~mermaid
flowchart TD
    A["Source structure<br/>ApplicationModules + Documenter"] --> C["Comparison matrix<br/>boundaries + direction + edge types"]
    B["Runtime interactions<br/>Observations + spans + events"] --> C
    D["Infrastructure<br/>process, HTTP, DB, broker"] --> B
    C --> E["Explain discrepancies<br/>and re-verify"]
~~~

**Actuator exposing module info** typically reflects the loaded application structure; merely reading a structural Actuator endpoint **does not produce** a graph of actual calls. Runtime cross-checking still requires telemetry from metrics, tracing, event publications, or dedicated instrumentation.

## 3. Running Example: A Four-Module Store Application

Suppose the application's root package is **com.example.store** with direct child modules:

~~~text
com.example.store
├── StoreApplication.java
├── catalog/
│   ├── CatalogApi.java
│   └── internal/
├── orders/
│   ├── OrderService.java
│   ├── events/
│   │   └── OrderPlaced.java
│   └── internal/
├── billing/
│   └── BillingEventListener.java
└── notifications/
    └── NotificationEventListener.java
~~~

Modules under Spring Modulith's package conventions:

- **orders** accepts order placement commands and calls **catalog** to verify items.
- After saving the order, **orders** publishes **OrderPlaced**.
- **billing** and **notifications** subscribe to **OrderPlaced**. The event type sits in `orders`'s public interface or an explicitly declared **named interface**; handlers do not directly import classes under **orders.internal**.
- Each module keeps its internal implementation inside its own package boundary.

Illustrative code snippets:

~~~java
// In the orders module
@Service
class OrderService {
    private final CatalogApi catalog;
    private final ApplicationEventPublisher events;

    OrderService(CatalogApi catalog, ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    void placeOrder(String sku, int quantity) {
        catalog.assertAvailable(sku, quantity);
        // Persist the order and determine the real ID here.
        events.publishEvent(new OrderPlaced("ORD-1001"));
    }
}
~~~

~~~java
// In the billing module; OrderPlaced is an event type exposed by orders.
@Component
class BillingEventListener {
    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Create a billing record for event.orderId().
    }
}
~~~

The snippets above only illustrate interaction paths; building a runnable project requires declaring/importing classes per your real layout, **CatalogApi**, the **OrderPlaced** record, repositories, and transaction configuration. **@ApplicationModuleListener** is Spring Modulith's listener mechanism for cross-module event integration; check transaction, async, and retry semantics for your project version and configuration.

In source code, type-dependency edges look like:

~~~text
orders        ──API──> catalog
billing       ──type──> orders::events
notifications ──type──> orders::events
~~~

For the **POST /orders** scenario, the expected runtime business flow is:

~~~mermaid
sequenceDiagram
    actor U as HTTP caller
    participant O as orders
    participant C as catalog
    participant E as Event publisher
    participant B as billing
    participant N as notifications
    U->>O: placeOrder()
    O->>C: assertAvailable()
    C-->>O: OK
    O->>E: publish OrderPlaced
    E-->>B: deliver OrderPlaced
    E-->>N: deliver OrderPlaced
    Note over B,N: May be processed asynchronously
~~~

**Common point of confusion:** on the source graph, **billing → orders::events** exists due to type references; on the event-flow graph, **orders → billing** reflects the publisher delivering to the consumer. These are two ways of describing the same valid design, not automatically *architecture drift*.

## 4. Capturing Source Topology with Spring Modulith

Spring Modulith identifies application modules from package structure and API exposure rules; **ApplicationModules** lets you inspect the modules detected by the framework. First, ensure Spring Modulith dependencies align with the **Spring Boot BOM** and are centrally version-managed. Commonly involved artifacts:

| Component | Purpose |
| --- | --- |
| **spring-modulith-starter-core** | Core module design and detection support. |
| **spring-modulith-starter-test** | Support for module-level testing. |
| **spring-modulith-docs** | Generates docs/diagrams at test or build time. |
| **spring-modulith-actuator** | Exposes module metadata at runtime via Actuator, depending on config. |
| **spring-modulith-starter-observability** | Adds module-interaction observability integration alongside the app's telemetry stack. |
| **spring-boot-starter-actuator** | Spring Boot management endpoints, health, and metrics. |

Artifact names, BOMs, and integration properties may vary by Spring Modulith version. Use a release line compatible with your project's Spring Boot version and pin versions when collecting evidence.

### 4.1. Verifying Module Boundaries from Source

In **src/test/java**, create a test:

~~~java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
~~~

**verify()** detects architectural issues supported by Spring Modulith, such as dependency cycles among modules and boundary-violating access to internal implementations. Use **allowedDependencies**, **@NamedInterface**, and module declarations when stricter dependency contracts are needed. This check is **not** a performance or load test, nor does it confirm a call path actually executed.

### 4.2. Generating Diagrams for Reviewers

If **spring-modulith-docs** is on the test classpath, you can generate PlantUML diagrams from the source model:

~~~java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void writeModuleDiagrams() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
~~~

Diagram artifacts generated by **Documenter** serve as the **source baseline**. Depending on the Spring Modulith version, you can also export Module Canvases/docs and configure output folders via the corresponding APIs. Record the application name, **Git commit**, Spring Modulith version, package/module rules, and generation timestamp in your report; without knowing which deployment a snapshot matches, comparisons are unreliable.

When the diagram unexpectedly misses modules or shows too many, check first the root package of the **@SpringBootApplication** class, subpackage organization, and module detection rules. Do not tweak observability first to fix source-detection mistakes.

### 4.3. Defining Reference Boundaries

A clear convention for the example:

| Module | API/types permitted externally | Internals that must not be called directly |
| --- | --- | --- |
| catalog | **CatalogApi** | Repositories and internal stock calculations |
| orders | Command-handling API, **orders::events** holding OrderPlaced | OrderRepository, internal services |
| billing | Contracted billing API/consumers | Ledger entries and adapter implementations |
| notifications | Contracted notification API/consumers | Template renderers and delivery adapters |

If **billing** imports **orders.internal.OrderRepository**, refactor the design or define an explicit allowed API. If **billing** only references **OrderPlaced** from the exposed named interface, that is an intentional dependency.

## 5. Runtime Observation: Actuator, Module Observations, and Tracing

To see runtime execution paths, combine multiple telemetry sources rather than relying on a single endpoint.

### 5.1. Actuator for Status and Metadata

Enable Spring Boot Actuator, then expose only the endpoints required for the test environment. Example in **application.yml** for development:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
  tracing:
    sampling:
      probability: 1.0
~~~

**sampling.probability: 1.0** is suitable only for hands-on exercises or controlled test runs so traces aren't missed; production must weigh traffic volume, cost, and privacy. You may also need a Micrometer Tracing bridge/exporter and OTLP/Zipkin target configuration matching your real observability stack; setting the sampling property alone **does not create** a trace export pipeline.

When using **spring-modulith-actuator**, check the actual module endpoint provided by your library version and configure exposure accordingly. **/actuator** lists currently exposed endpoints; the module metadata endpoint shows *which structure the app recognized at startup*, not proof that an A → B call happened.

Never expose management endpoints, trace UIs, or internal metrics openly to the Internet. In production, enforce network restrictions and Spring Boot Actuator security.

### 5.2. Observing Internal Interactions

**spring-modulith-starter-observability** integrates Spring Modulith with Spring Boot/Micrometer observation. For instrumented modules and components, spans/observations can capture module entry points and inter-module calls. Span counts, names, and tags depend on version, component types, configuration, and actual execution paths.

Verify *in practice* which fields traces contain:

- Can source/target modules be reliably inferred from spans or from an authoritative package/bean-to-module mapping?
- Is there a **parent span** or causal link connecting the root request to business work in another module?
- Are execution timestamp, instance, build version, transaction, and invocation kind (sync/async/event) recorded?
- Does sampling or batching introduce gaps in telemetry?

Rely on **real traces/spans**; never infer runtime topology solely from the Actuator diagram. If an interaction kind is not instrumented by the starter, add **Micrometer Observation** at module APIs or suitable interceptors; keep module tags low-cardinality and keep module names consistent.

Illustrative business observation for a manual instrumentation point:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

class CheckoutUseCase {
    private final ObservationRegistry registry;
    private final OrderWorkflow workflow;

    CheckoutUseCase(ObservationRegistry registry, OrderWorkflow workflow) {
        this.registry = registry;
        this.workflow = workflow;
    }

    void submit(CheckoutCommand command) {
        Observation.createNotStarted("orders.submit", registry)
                .lowCardinalityKeyValue("application.module", "orders")
                .observe(() -> workflow.submit(command));
    }
}
~~~

This is an **operation measurement point inside orders**, not an edge to another module. To infer A → B, observe at B's boundary along with A's calling context, or record the source/target pair via a reliable measurement point. Never turn arbitrary observations into edges based solely on span names.

### 5.3. Metrics and Traces Complement Each Other

| Data source | What it answers well | Insufficient to conclude alone |
| --- | --- | --- |
| Health/Actuator | Is the app up? How is the module structure loaded? | Which module each individual request called. |
| Module/operation metrics | Invocation counts, errors, latency by controlled tags | Full causal chains from aggregated numbers alone. |
| Distributed tracing | Related spans within a request, latencies, parent/child | Requests dropped by sampling or uninstrumented paths. |
| Event publication status | Which events were emitted, succeeded/failed/pending if persisted | That every handler acknowledged delivery if uninstrumented. |
| Structured logs | Detailed records with trace ID, module, event ID, version | A complete graph if correlation is missing or logs are filtered. |

## 6. Asynchronous Events and Context Propagation

A cross-module flow can split into two stages:

1. **orders** receives an HTTP request, validates the order, and publishes **OrderPlaced**.
2. **billing** processes the event on its own thread or transaction; **notifications** may run later.

APM tools often render this as disconnected traces. Never conclude **billing** is independent of the ordering flow merely because parent/child linkage is absent.

Spring Modulith supports publications and listeners integrated with Spring Application Events. Configuring persistence for event publications lets you track incomplete publications and support retries according to your version's capabilities; that **does not automatically ensure** the entire trace chain preserves context across thread/process boundaries.

### 6.1. Data to Carry in Events

In multi-module applications, events need a stable business identifier; separate correlation metadata from sensitive data.

~~~java
public record OrderPlaced(
        String eventId,
        String orderId,
        java.time.Instant occurredAt
) {}
~~~

When traces need linking, the publisher can log **eventId** alongside **traceId** in structured logs; the consumer logs **eventId** and its **current traceId**. If events pass through a broker or durable storage, design context propagation in metadata/headers per that infrastructure's standards without mixing transient trace details into stable business contracts.

Every consumer should enforce **idempotency** on `eventId` so re-processing an event never creates unintended duplicate charges or notifications.

### 6.2. Checking Context Across Thread Switches

Trace/MDC state is typically bound to thread context. With **@Async**, schedulers, custom executors, callbacks, or message brokers, confirm the framework and application have matching **context propagation** configured. Spring Framework/Micrometer provide components for this, yet not every executor applies them automatically.

Example attaching **ContextPropagatingTaskDecorator** to a self-managed executor in a Spring Framework environment supporting this API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncExecutionConfiguration {

    @Bean(name = "orderEventExecutor")
    ThreadPoolTaskExecutor orderEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setThreadNamePrefix("order-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

**Important:** only tasks **actually running on this executor** benefit from the decorator. Registering a new bean does not automatically make every **@ApplicationModuleListener** use it. Identify which executor the Spring async/event multicaster uses and configure that dispatch path. When events traverse a broker or replay after startup, use message-header propagation and causal linking rather than assuming the original thread context is still alive.

A helpful test is running the same order scenario and checking both listener paths: **traces connect or share a clear correlation/event ID**, logs preserve context, and business outcomes never depend on tracing being active.

## 7. Collecting Two Comparable Snapshots

A comparison is valid only when the **source snapshot** and **runtime snapshot** come from the same build. Minimum evidence table:

| Field | Example | Why it is needed |
| --- | --- | --- |
| Source revision | Git commit **a1b2c3d** | Knows which code produced the module graph. |
| Runtime revision | Same commit **a1b2c3d** | Avoids comparing an old running build against newer source. |
| Application | **store-api** | Establishes the boundary of one application. |
| Environment | **staging** | Topology may differ from production due to config/feature flags. |
| Time window | 10-minute window with explicit timezone | Covers the traces and events being compared. |
| Scenario | **placeOrder / ORD-1001** | Identifies which business branch ran. |
| Sampling | **100% for the test scenario** | Assesses risk of missing traces. |
| Evidence | Span IDs, trace IDs, event IDs, endpoints/metrics/logs | Makes every finding traceable. |

**Note:** commits in the table are format examples only. In practice, record the exact revision of your running artifact rather than copying sample values.

### Recommended Collection Workflow

1. Build the application at a known revision. Run **ApplicationModules.verify()** and generate the module graph for that exact revision.
2. Start the same artifact in a test environment with module observability and an active exporter; verify Actuator/trace sources actually emit data.
3. Execute the **placeOrder** scenario and at least one failure branch (such as a nonexistent SKU) with sufficiently high trace sampling.
4. Wait for asynchronous handlers to finish, or explicitly record wait windows and pending publications. Never capture a snapshot while events are still mid-flight and call it the final topology.
5. Extract spans/observations and publication metrics/logs from that exact window. Identify modules using the package/bean → module mapping generated in step 1.
6. Aggregate into **SYNC_CALL**, **EVENT_PUBLISH/CONSUME**, and **EXTERNAL_CALL** edges, each backed by at least one evidence reference.

Do not rush to force runtime data into PlantUML immediately. An **evidence-backed edge table** is usually far easier to audit than dashboard screenshots.

## 8. Normalizing Edges Before Comparison

Represent each edge in a unified data model:

~~~text
Edge = {
  sourceModule, targetModule,
  relationType, operationOrEvent,
  sourceRevision, runtimeRevision,
  scenario, timeWindow,
  evidenceIds, observationCoverage
}
~~~

Normalization rules:

- Use Spring Modulith **application module names** as keys, not ambiguous bean names or APM service names that represent the whole process.
- Distinguish **edge direction**: caller → callee for sync; publisher → consumer for event flow; consumer → event-exposing module for Java type dependencies.
- For an event, store both the type dependency and the publisher/consumer relationship; **never silently flip arrows**.
- Exclude intra-module steps from the *inter-module* graph; keep them in detailed traces if needed to explain latency.
- Label databases, downstream HTTP services, and brokers as **external**.
- Do not infer an edge solely from two spans appearing without parent/link relationships, event IDs, or credible causal evidence.
- Record **observationCoverage** as sufficient/insufficient/unknown; if sampling is low or instrumentation is missing, do not use set subtraction to claim a path does not exist.

### Comparison Table for the Example

| Expected relationship | Source evidence | Runtime evidence to look for | Conclusion under sufficient observation |
| --- | --- | --- | --- |
| **orders → catalog** (sync) | OrderService depends on CatalogApi | Span entering catalog originating from orders flow | Valid if using the exposed API. |
| **orders → billing** (event flow) | billing depends on **orders::events** API | OrderPlaced EventId handled by billing listener | Valid; source type dependency runs opposite to event flow. |
| **orders → notifications** (event flow) | notifications depends on **orders::events** API | Matching EventId processed by notifications handler | Valid if completed, or explicitly mark pending. |
| **billing → catalog.internal** (sync) | Not designed; if referenced, verify should flag it | Trace showing direct call to internal implementation | Investigate boundary violation. |
| **orders → external payment API** | Absent from hypothetical ordering flow | Outbound HTTP client span to payment provider | Check whether this is a design change or misattributed module instrumentation. |

When automating comparisons, only subtract edge sets of the **same relation type and same direction convention**:

~~~text
observedSyncUnexpected = observedSyncEdges - approvedSyncBoundaries
sourceSyncNotObserved  = sourceSyncEdges - observedSyncEdges

eventFlowUnexpected   = observedEventFlows - expectedEventFlows
eventFlowNotObserved  = expectedEventFlows - observedEventFlows
~~~

Both **NotObserved** sets merely mean *no evidence captured within the measurement scope*; they are not automatically bugs. **Unexpected** sets also require verifying mapping, sampling, proxies/reflection, feature flags, and contract changes before flagging a violation.

## 9. Identifying Architecture Drift and Observational Blind Spots

Classify discrepancies by root cause; the same dashboard symptom can have multiple explanations.

### Case A: Runtime Shows an Unpermitted Call Path

For example, a trace shows **billing → catalog.internal.StockRepository**. If the mapping matches the runtime revision and module map, this indicates boundary crossing. Fix: locate the call site, check **ApplicationModules.verify()**, define a valid interface in catalog or move logic to the right module. Never silence the span revealing the bug as a workaround.

### Case B: Source Has a Dependency Not Yet Seen at Runtime

For example, **notifications → orders::events** appears in source, yet no event reaches notifications. Check possibilities: the scenario never emitted OrderPlaced, a feature flag is off, the listener isn't registered, the event is pending, the transaction rolled back, trace linkage broke across threads, or sampling dropped it. Only after full observability is confirmed and the path should have executed should you treat it as a business/configuration defect.

### Case C: Event Flow Mistaken for a Reverse Dependency

Runtime records **orders → billing** via events, while the module graph shows **billing → orders::events**. Do not alter code to force both arrows to point the same way. Record **type dependency** and **event delivery** as two distinct relation types, and check the event contract plus publisher/consumer decoupling.

### Case D: Lost Trace Context

The root request sits in **orders** while another trace starts in **billing**, both logging the same **eventId**. This may be context loss across async/brokers or a tracing model that does not link async work as parent-child. Check the executor and propagation, event ID correlation, timestamps, span links/headers, and processing delays. Conclude a business failure only if execution itself failed—not merely because the APM graph drew two trees.

### Case E: Module Graph Changed While Traces Have Not

A newly imported API has not yet been called, or an old path was refactored away while dashboards still retain traces from the prior deployment. Verify revision, timestamps, cached docs, and telemetry retention windows before touching code.

### Case F: Aggregate Metrics Differ from Event Counts

One event can have multiple consumers; retries or replays can push handler invocation counts higher than published event counts. Compare by **eventId + consumer + attempt/status** rather than concluding failure from raw counter comparisons. Establish clear rules for at-least-once delivery and idempotency.

## 10. Verifying with Tests and Repeatable Observations

An effective strategy spans three layers, each mitigating a distinct risk:

| Layer | Tools | Primary guarantee |
| --- | --- | --- |
| **Source architecture** | ApplicationModules.verify(), Documenter, and allowedDependencies rules | Boundaries are recognized; direct dependencies obey design. |
| **Application/module integration** | **@ApplicationModuleTest**, listener tests, business tests | Flows inside one or more modules function correctly. |
| **Runtime evidence** | Actuator, Micrometer/trace export, event publications/logs, live HTTP scenarios | Call paths actually ran and produced comparable runtime telemetry. |

Example path verification matrix:

| Scenario | Expected | Evidence to save |
| --- | --- | --- |
| Valid order placement | orders calls catalog, publishes OrderPlaced, billing and notifications handle it | One trace or traces linked by eventId; publication status; business outcome. |
| Nonexistent SKU | orders calls catalog, rejects order; no OrderPlaced created | HTTP/domain error result; no new publication for that run's orderId. |
| Billing fails once | Publication/handler reports error or pending, retries per config | Event ID, attempt, handled exception, final outcome, and idempotency. |
| Async listener | Context propagates across thread boundary or links via correlation ID | Span/link, logs, executor, eventId, and completion time. |
| Call bypassing internal API | Architecture test catches dependency within verification scope | Failing test report showing source/target modules and call site. |

In CI, run **.verify()** and generate graph docs on every code change. For observability tests, build repeatable conditions and scenarios on an integration environment without needing full production APM on every commit. Separate **source-rule failures** from **missing-telemetry warnings** so pipelines do not break over sampling or transient exporter glitches.

## 11. Reading Operational Telemetry in Proper Context

Topology reveals the *path*. Metrics and tracing also answer *whether the path is healthy*. For each critical edge, track:

- **Throughput:** calls or publication/handler invocations per unit time.
- **Latency:** module or handler latency; for async flows, separate queue wait time from processing time.
- **Error rate:** exceptions/faults, incomplete publications, timeouts, and retries.
- **Fan-out:** how many consumers one event reaches, and which consumer is slow.
- **Context completeness:** fraction of interactions traceable back to their origin request/event in controlled runs.

Never put **orderId**, emails, phone numbers, random eventIds, or traceIds into low-cardinality metric labels: unique strings explode metric series. Keep identifying details in **traces/logs with appropriate retention, masking, and access controls**; use only bounded labels on metrics such as **module**, **operation**, **result**, and **environment**.

Operational hygiene to uphold: traces can capture method names, request attributes, and sensitive integration payloads. Limit input tags, mask private data, tune sampling/retention, and lock down Actuator/collectors. Detailed diagrams aid troubleshooting but must not expose internal structure to unauthorized users.

## 12. Step-by-Step Hands-On Workflow

Conduct an independently reviewable comparison pass:

1. **Prepare baseline:** sketch the four modules **catalog**, **orders**, **billing**, **notifications**; define public APIs, event contracts, and expected sync/event relationships.
2. **Verify source:** run **ApplicationModules.of(StoreApplication.class).verify()**; export the module graph with **Documenter** and record the build revision.
3. **Enable observability:** configure Actuator and Spring Modulith observability; confirm the backend receives traces/metrics from the app. Pick a short test window with suitable sampling.
4. **Run scenarios:** place a valid order, trigger a failing order, and simulate one handler retry. Track publications until completion or explicitly record pending status.
5. **Extract evidence:** export observed interactions tagged with **trace/span ID**, **eventId**, revision, scenario, timestamp, and observation coverage.
6. **Normalize:** map spans to modules using package/bean → module rules; distinguish **SYNC_CALL**, **EVENT_FLOW**, **EXTERNAL_CALL**, and source type dependencies.
7. **Compare:** classify edges into designed-and-observed, not-observed, unexpected, and insufficient-evidence; document the reason for every discrepancy.
8. **Adjust and re-test:** fix boundary-crossing call sites or adjust instrumentation/context propagation if needed. Re-run the exact scenarios, confirming matching source/runtime revisions.

### Sample Comparison Report

| Source → Target | Edge type | Expected | Observed | Evidence | Conclusion |
| --- | --- | --- | --- | --- | --- |
| orders → catalog | Sync | Yes | Yes | Trace T1 / span S2 | Matches design |
| orders → billing | Event flow | Yes | Yes | Event E1 / handler B1 | Matches design |
| orders → notifications | Event flow | Yes | Unconfirmed | Event E1 / pending | Wait or inspect listener |
| billing → catalog.internal | Sync | No | No | Architecture test / trace window | No violation seen in measured scope |

**IDs T1/S2/E1/B1 are illustrative symbols**, not evidence from a live system. Real reports need links or identifiers pointing to verifiable telemetry. When data is insufficient, mark **unconfirmed** instead of coloring status green.

### Self-Check Questions

1. Why is **billing → orders::events** in source compatible with the **orders → billing** flow when events are emitted?
2. Why is reading the module graph from Actuator insufficient to prove an A → B call happened at runtime?
3. When a trace omits `notifications`, what possibilities must be checked before concluding that module was never invoked?
4. How does context propagation across an executor differ from propagation across a broker with durable event storage?
5. Why should snapshots share the same revision, scenario, and observation window?
6. What mechanisms can cause an edge to appear in runtime traces without a direct Java dependency?

**Deliverables:** (1) module graph from source, (2) evidence-backed runtime edge table, (3) comparison table separating sync, event flow, and external calls, (4) list of discrepancies with hypotheses/verification, and (5) architecture test results. This is how Spring Modulith, Actuator, event metrics, tracing, and context propagation work together to verify modular architecture in a running Spring Boot application.
