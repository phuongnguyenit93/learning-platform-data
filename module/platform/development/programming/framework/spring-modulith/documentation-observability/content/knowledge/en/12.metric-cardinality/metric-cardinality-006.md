# Module Identifier and Module Name Usually Have Low Cardinality

## Learning Objectives

In the **Cardinality** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we explore why the two labels `module.identifier` and `module.name` are usually well-suited for classifying metrics and traces in a Spring Boot application using Spring Modulith.

After this lesson, you will be able to:

1. Explain **metric label cardinality** and why a single metric name can produce many distinct time series.
2. Describe the roles of `module.identifier` and `module.name` in **Module Entry Spans** and **application event metrics** produced by Spring Modulith.
3. Demonstrate by example that a finite module count makes these two attributes **usually low cardinality** within a deployment.
4. Distinguish **unique values per tag** from **tag combinations that actually occur**; avoid multiplying two correlated labels as if they were independent variables.
5. Estimate cardinality cost when adding `module.invocation-type`, event type, environment, instance, tenant, or business IDs.
6. Recognize scenarios where cardinality still grows: module renames, concurrent releases, multi-service aggregation, mislabeled data, and long-term telemetry retention.
7. Design dashboards, alerting rules, and verification steps to leverage module metadata without putting sensitive or unbounded values into metric tags.

**Scope:** Spring Modulith helps document application module boundaries via the module graph and Actuator, while observing runtime interactions through Micrometer, event metrics, tracing, and context propagation. This lesson focuses on **label value diversity** in metric series; how low/high cardinality behaves also depends on specific framework versions, registries, exporters, and monitoring backends.

---

## 1. What Is Cardinality?

In a metrics system, a **time series** is typically distinguished by:

- the measurement name (**metric name**), e.g., `module.events.published`;
- the set of metric tag **key=value** pairs, e.g., `module.identifier=orders` and `module.name=Orders`;
- occasionally additional infrastructure labels attached externally, such as `service`, `environment`, `instance`, or `cluster`.

For example, the three lines below are three distinct series of the same metric name because their tag sets differ:

~~~text
module.events.published{module.identifier="orders",module.name="Orders"}
module.events.published{module.identifier="inventory",module.name="Inventory"}
module.events.published{module.identifier="payments",module.name="Payments"}
~~~

**The cardinality of a tag** is the number of distinct values that tag can take within the dataset under examination. For example, across the three series above:

- the cardinality of `module.identifier` is **3**;
- the cardinality of `module.name` is **3**;
- the number of actually observed two-tag combinations is **3**, not 3 × 3 = 9.

**The cardinality of a measurement by label set** is the number of distinct combinations actually created for the same metric name within a defined time range and data source scope. This count matters for storage, indexing, and querying in the metrics backend.

### 1.1. Low Cardinality and High Cardinality

Micrometer Observation categorizes key-values into two groups:

| Group | Characteristics | Suitable Examples |
| --- | --- | --- |
| **Low-cardinality key-values** | Has a **finite, controlled** value set within expected operational scope. | `module.identifier`, `module.name`, `module.invocation-type`, `result=SUCCESS/ERROR`. |
| **High-cardinality key-values** | Can have very many values, often changing per request, entity, or method. | `orderId`, `customerId`, `traceId`, URLs with dynamic IDs; `module.method` is classified by Spring Modulith in the high-cardinality observation keys group. |

According to Micrometer documentation, **only low-cardinality key-values are used as meter tags** by standard Observation API metric handlers. High-cardinality key-values are excluded from meters by that mechanism to prevent series explosions. Tracing may still consume high-cardinality attributes when the infrastructure permits.

This **does not mean** marking something high-cardinality allows dumping sensitive data into the system. Trace attributes also require storage limits, access controls, and data handling policies.

### 1.2. Cardinality Depends on Measurement Scope

A statement like “a tag has cardinality 8” only makes sense when specifying:

- On **one instance** or across the whole service?
- Within **one release** or across years of releases?
- On **one metric name** or across all metrics?
- In **one environment** or across dozens of environments?
- Over a 5-minute window or across full retention?

For instance, an application may currently have only eight modules; after a year of renames and added modules, historical storage in the backend might contain twenty distinct technical names. That is still low cardinality compared to request IDs, yet it does not mean the count stays eight at all points in time.

## 2. How Does Spring Modulith Determine These Two Labels?

Spring Modulith detects **application modules** from the application's structure and configuration rules. An e-commerce application might be divided into:

~~~text
com.example.shop
├── orders
├── inventory
├── payments
├── shipping
└── catalog
~~~

In an application with a stable module structure, the number of modules is a finite set determined by **source code and module detection configuration**, unlike order counts or user counts that grow daily.

### 2.1. Meaning of `module.identifier`

`module.identifier` represents the **technical identifier of the application module** detected by Spring Modulith. In the example above:

~~~text
orders
inventory
payments
shipping
catalog
~~~

These are architecturally meaningful values suitable for filtering questions such as:

- In which module are calls running slow?
- Which module emitted the domain events recorded by instrumentation?
- Is there a new or renamed module after the latest release?

This technical identifier is **not**:

- a business ID like `orderId` or `paymentId`;
- a trace ID or span ID;
- a fresh ID generated per request;
- a key guaranteed immutable across every application refactoring.

A refactoring can change the identifier if module detection or naming changes. Thus, treat the identifier as stable **within a given release and module detection policy**, rather than promising permanent immutability.

### 2.2. Meaning of `module.name`

`module.name` is the **module name** included in observability metadata for readability and grouping. It typically maps to the same set of application modules represented by the identifier.

Example:

| `module.identifier` | Illustrative `module.name` |
| --- | --- |
| `orders` | `Order Management` |
| `inventory` | `Inventory` |
| `payments` | `Payments` |
| `shipping` | `Shipping` |
| `catalog` | `Product Catalog` |

Display names can differ from identifiers and change for business phrasing. That makes them convenient for dashboards, yet **display names should not serve as durable business keys** linking data across systems over time unless the team owns an explicit naming contract.

### 2.3. Spring Modulith Documentation Classifies Them as Low Cardinality

According to Spring Modulith documentation:

- Module Entry Spans carry the keys `module.identifier`, `module.name`, `module.invocation-type`, and `module.method`.
- The `ModulithObservations.LowKeys` enum defines `MODULE_IDENTIFIER`, `MODULE_NAME`, and `INVOCATION_TYPE`.
- `module.method` is documented under the high-cardinality keys group for module observations.
- The aggregate `module.events.published` metric has low-cardinality keys `module.event.type`, `module.identifier`, and `module.name`.
- Per-event-type metrics also carry `module.identifier` and `module.name` keys, and can be further customized via an application event metrics customizer.

**Important distinction:** “classified as low-cardinality by the framework” is an **instrumentation convention** reflecting typical application structure. It is not a mathematical proof that any value an application puts into this key will always remain small and stable.

## 3. Why Do Both Labels Usually Have Low Cardinality?

There are three reasons:

1. **The module set is tied to architecture, not individual transactions.** Adding an order, payment, or request does not automatically create a new application module.
2. **Module count usually changes across releases, not with traffic.** Scaling requests from 100 to 1,000,000 still traverses the same set of modules in the running build, provided the architecture hasn't changed.
3. **Identifier and name are strongly correlated.** One technical module normally has one display name at a given point in time, so the number of `(module.identifier, module.name)` combinations is roughly the module count rather than the product of two independent cardinalities.

### 3.1. Module Count and Event Volume Are Very Different Quantities

Suppose an application has:

- 8 application modules;
- 250,000 orders/day;
- 500,000 application event publications/day;
- 40,000 active users/day.

When attaching `module.identifier` to publication metrics:

- the **measurement count** can increase with event volume;
- the number of **distinct identifier values** still generally remains within the 8-module set;
- the number of **time series by module label** need not grow to 500,000 if no other dynamic labels exist.

The counter inside each series can grow from 0 to a huge number; a large counter value **does not increase cardinality**. Cardinality increases when the number of **distinct label sets** increases.

### 3.2. Module Names May Change Yet Still Stay in a Small Set

Suppose the first release has:

~~~text
module.identifier=orders
module.name=Orders
~~~

A later release changes the display name:

~~~text
module.identifier=orders
module.name=Order Management
~~~

At any moment with one active release, one identifier pairs with one name. However, if the backend retains both releases, it sees two label sets:

~~~text
(orders, Orders)
(orders, Order Management)
~~~

Cardinality over time grew slightly, yet fundamentally it remains bounded by **the number of module names the application has used**, not growing per request.

Therefore the accurate conclusion is: **module identifier and module name usually have low cardinality within a single deployment; monitor changes when aggregating multiple releases and services**.

## 4. Calculating Series Count Properly: Do Not Blindly Multiply Every Cardinality

A common mistake is seeing 8 identifiers and 8 names and predicting 64 label sets. That is only an **upper bound** when two sets can combine arbitrarily; in real architecture, the two labels have a module-level mapping relationship.

Suppose there are 8 modules, each with one unique identifier and one name:

| Module | identifier | name | Actual Pairs |
| --- | --- | --- | --- |
| 1 | `orders` | `Orders` | 1 |
| 2 | `payments` | `Payments` | 1 |
| 3 | `inventory` | `Inventory` | 1 |
| 4–8 | Remaining modules | Corresponding names | 5 |

We have:

\[
|\mathrm{identifiers}|=8,\quad |\mathrm{names}|=8,\quad
|\mathrm{pairs}|=8.
\]

**There are not 64 pairs** if each identifier pairs with only one name at a given time.

### 4.1. When Adding Invocation Type

Suppose each module can be entered via two invocation types: `bean` and `event listener`. In the case where **every module sees both invocation types**, the maximum combinations for one observation name is:

\[
8\ \text{module pairs}\times 2\ \text{invocation types}=16.
\]

If only 3 modules have event listeners, actual combinations are fewer than 16.

Still, how many real series exist in a backend also depends on:

- which meter/observation names are created;
- which tags are actually converted into metric labels;
- which samples or code paths have executed;
- accompanying common tags, resource labels, and instance labels;
- how the backend normalizes names and tags.

### 4.2. When Adding Environment and Instance

Suppose:

- 8 modules;
- at most 2 invocation types per module;
- 3 environments;
- 5 instances per environment.

If every combination occurs under one metric name, the **illustrative upper bound** is:

\[
8\times 2\times 3\times 5=240\ \text{series}.
\]

This is purely a full-combination illustration. In reality, instances may not create identical meters, backends may place instance/namespace at another layer, or certain combinations may never execute.

To estimate accurately, **count label sets actually produced in the real pipeline**, rather than just multiplying individual tag value counts.

### 4.3. When Adding orderId

Suppose each module handles 100,000 distinct `orderId`s and the application attaches `orderId` as a **low-cardinality metric tag**. If all combinations occur, series counts can jump by hundreds of thousands or more.

This is a shift in the **nature of cardinality**: order counts grow with business activity, whereas module counts usually grow with design and releases.

| Label | Value Source | Cardinality Trend |
| --- | --- | --- |
| `module.identifier` | Application module model | Usually low and bounded by architecture. |
| `module.name` | Module name | Usually low; may grow after renames/releases. |
| `module.invocation-type` | Invocation kinds classified by framework | Very few values in the current model. |
| `module.event.type` | Application event types in source code | Usually finite, though higher than module count and can grow across releases. |
| `orderId` | Per order | High; grows with transaction volume. |
| `traceId` | Per trace | Very high; never use as a metric label. |
| `customerEmail` | Per user | High and sensitive. |

## 5. Where Labels Appear in Spring Modulith

### 5.1. Module Entry Span

Spring Modulith can instrument calls into Spring components belonging to an application module's API, creating Micrometer observations/spans for module entries. Documented keys include:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Identifier of the entered application module. |
| `module.name` | Name of the application module. |
| `module.invocation-type` | Entry kind, e.g., “bean” or “event listener”. |
| `module.method` | Method executed at the instrumented point. |

Among the observation keys published by Spring Modulith, the first three are low-cardinality; `module.method` belongs to the high-cardinality group.

A **mocked** example span looks like:

~~~yaml
name: "inventory module entry"
attributes:
  module.identifier: inventory
  module.name: Inventory
  module.invocation-type: bean
  module.method: InventoryFacade.reserve
durationMs: 17
~~~

This is **not** a mandatory payload format from the framework. Actual span names and attributes depend on the tracing bridge, conventions, exporter, and backend.

Even though `module.method` is also a finite set in a build's bytecode, Spring Modulith classifies it as a high-cardinality observation key because method counts and variants can greatly exceed module-level dimensions. Do not attach methods as metric tags simply because “the codebase has few methods” without evaluating cardinality and your pipeline.

### 5.2. Event Publications Metric

Spring Modulith describes two metric groups:

| Metric | Role | Documented Low-Cardinality Keys |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of observed event publications. | `module.event.type`, `module.identifier`, `module.name`. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter for a single event type. | `module.identifier`, `module.name`; extra event-specific tags can be attached. |

For example, `OrderSubmitted` emitted from the `orders` flow can be represented per framework conventions with the corresponding module identifier/name.

**Caution:** These counters reflect **event publications recorded by instrumentation**, which is not synonymous with successful orders, committed listeners, or unique events when retries happen. Module tags categorize the observation source rather than turning metrics into a business ledger.

### 5.3. Module Graph and Actuator Are Not Time Series

The module graph or `GET /actuator/modulith` describes **structure and dependency relationships** in an application build. They are not time series metrics, yet they help cross-check:

- How many application modules does Spring Modulith recognize?
- What are the current technical and display names?
- Is there a new module after refactoring?
- Which modules are expected to appear in spans/metrics?

If a module exists in the graph but is absent from telemetry, it may simply be because that code path has not executed, instrumentation does not cover it, or sampling/exporter rules filtered it; do not conclude the module does not exist.

## 6. Diagram: Stable Module Graph, High Event Volume in Metrics

~~~mermaid
flowchart TB
    subgraph STRUCT["A Spring Boot Build"]
        O["orders"]
        P["payments"]
        I["inventory"]
        S["shipping"]
    end
    O -->|"publish OrderSubmitted"| E1["Many event publications"]
    P -->|"publish PaymentCaptured"| E2["Many event publications"]
    I -->|"publish StockRejected"| E3["Many event publications"]
    E1 --> MET["Micrometer metrics"]
    E2 --> MET
    E3 --> MET
    MET --> TAG["module.identifier, module.name"]
    TAG --> TS["Bounded module-level series set"]
    E1 -.-> ID["orderId, eventId vary per transaction"]
    ID -.-> WARN["Do not put dynamic IDs into low-cardinality metric tags"]
~~~

The diagram emphasizes: **event volume can be huge while the build's module set stays small and stable**. Only events that are instrumented, converted to metrics, and successfully stored appear in the backend; observed counts can be affected by pipeline and configuration.

## 7. When Is “Low Cardinality” No Longer Sufficient?

Module labels are not automatically safe in every context. Several exceptions require governance:

### 7.1. Multiple Services Pushing Data to the Same Backend

Suppose 50 services each have 10 application modules. The **backend-wide** set of module identifiers can contain hundreds of values. If multiple services reuse names like `orders`, attaching `service.name` is essential to distinguish sources.

The cardinality of the `(service.name, module.identifier)` label pair then depends on the **actual number of pairs**, not just unique identifiers across all services.

Without `service.name`, aggregating `module.identifier=orders` could accidentally sum numbers across different applications. The raw statistics might not be “wrong,” but dashboard interpretation would have the wrong scope.

### 7.2. Rolling Deployments and Multiple Releases

During canary/rolling deployments, two running versions may have different module names. Over one hour, a dashboard might see:

~~~text
release=2026.11-a, module.identifier=checkout
release=2026.11-b, module.identifier=orders
~~~

That can be an **intentional architectural change**, not necessarily an observability bug. Record source revision or version to explain the difference.

Avoid attaching a **per-request unique build code** to metric tags; build revisions are normally finite per deployment, yet they still expand series during rollout and retention windows. Calculate real value sets together with environment/instance labels.

### 7.3. Frequently Changing Display Names

`module.name` may be edited to match organizational terminology. If dashboards group by name and phrasing changes weekly, history fragments into multiple series.

Recommended practices:

- Use `module.identifier` as the technical grouping axis when identity is stable in the project.
- Use `module.name` for human-readable display where appropriate.
- Maintain mapping/migration steps when changing identifiers or display names.
- Review module graph changes alongside PRs/releases.

Do not treat technical names as strictly immutable: refactoring or changing module detection configuration can change identifiers as well.

### 7.4. Assigning Dynamic Values to Framework Keys

A custom `ModulithObservationConvention` or `ObservationFilter` could overwrite `module.name` with a request-derived value, for example:

~~~java
// DO NOT DO THIS: turns module name into a per-order dynamic label.
context.addLowCardinalityKeyValue(
    KeyValue.of("module.name", "orders-" + orderId)
);
~~~

This is an **anti-pattern**, not a recommendation. Doing so breaks module name semantics and turns a low-cardinality tag into a nearly unbounded set.

If you need business grouping, use a **separate tag** with a controlled value set, such as `shop.channel=WEB|STORE|PARTNER|OTHER`. Do not overwrite framework keys used for module identification.

### 7.5. Dynamic Modules Outside the Standard Spring Modulith Model

In Spring Modulith, application modules are typically detected from the deployment's source structure/configuration. A dynamic plugin system or tenant-defined per-request “module” has different semantics. Do not mechanically apply the low-cardinality assumption of **framework application modules** to dynamic plugin, tenant, or workflow IDs.

### 7.6. Adding Unbounded Tags to Per-Event Metrics

`ModulithEventMetricsCustomizer` lets you enrich per-event-type counters, yet an author could attach a many-valued field to the meter. In that case, **the metric still has low-cardinality `module.identifier`**, yet **the metric's total series count can become huge** due to the other tag.

Therefore, do not conclude “the metric is safe” just because `module.identifier` and `module.name` are safe. Audit **every tag on the final meter**.

## 8. Naming and Grouping Scope for Dashboards

A useful dashboard can start with these dimensions:

| Question | Suggested Grouping Labels | Nuance to Distinguish |
| --- | --- | --- |
| Which module appears most in entry spans? | `service.name`, `module.identifier` | Observed span count is affected by sampling, not total calls. |
| How long does each module take to process? | `module.identifier` and other backend-supported tags | Span/timer duration is not end-to-end workflow latency. |
| Which module publishes the most events? | `module.identifier`, `module.event.type` | Publication counters differ from completed consumer counts. |
| Which events are rising per module? | `module.identifier`, event type | Retries or duplicate publications may exist. |
| Did a module name change after a release? | `service.name`, `module.identifier`, `module.name`, revision | Renames can create new series; do not mistake them for traffic spikes. |

### 8.1. You Do Not Have to Keep Both Tags in Every Panel

If `module.identifier` and `module.name` form a nearly one-to-one mapping, keeping both can help readability while **not necessarily multiplying series counts**.

When defining dashboards:

- use identifier for technical filtering when stable analysis is the goal;
- use name for human display where helpful;
- when aggregating multiple services, always retain the service identifier;
- when module counts are large, sort/filter top N for UI readability without silently altering measurement meaning.

### 8.2. Do Not Invent Per-Request “Module Names”

A dashboard wanting to group by customer or campaign might be tempted to turn `module.name` into `orders-campaign-123`. This mixes architecture with business data and breaks module graph correlation.

If business grouping is needed, define a **dedicated label** and maintain a finite value set such as:

~~~text
shop.channel=WEB
shop.channel=STORE
shop.channel=OTHER
~~~

Still measure how much adding this label multiplies series count; not every enum value belongs in a metric tag if dashboards do not use it.

## 9. Spring Boot Application Configuration Examples

### 9.1. Enabling Spring Modulith Observability

With Gradle and a compatible managed Spring Modulith BOM:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

The Insight starter brings in Module Actuator and observability infrastructure. If you only need instrumentation without the full starter, you can use `spring-modulith-observability-core` per your running version's guide.

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

**Note:** Enabling instrumentation does not mean a tracing backend is configured. Exporting spans requires a Micrometer tracing bridge/exporter and collector setup. Metrics and traces may have different storage mechanisms, sampling, and retention periods.

### 9.2. Inspecting Controlled Actuator Output

If the application uses Spring Boot Actuator and you want to view metric lists in a development environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,modulith
~~~

This is an **explicit exposure configuration**, not exposing all endpoints by default. With default port and base path, you can test:

~~~bash
curl --fail-with-body --silent --show-error \
  http://localhost:8080/actuator/metrics

curl --fail-with-body --silent --show-error \
  http://localhost:8080/actuator/modulith
~~~

`/actuator/modulith` reveals **module structure**, helping verify identifier/name counts. `/actuator/metrics` shows registered meters once data exists. Meter/label names on exporters such as Prometheus may be normalized differently.

In production, management endpoints must be protected with appropriate authorization and network restrictions. Module metadata can expose internal architecture; never leave it open publicly.

### 9.3. Do Not Manually Re-Instrument Module Spans Already Handled by the Framework

The following example directly illustrates **Micrometer's low-cardinality semantics**, not a default way to recreate module entry spans:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

void demonstrateLowCardinality(ObservationRegistry registry) {

    Observation.createNotStarted("shop.demo.module", registry)
        .lowCardinalityKeyValue("module.identifier", "inventory")
        .lowCardinalityKeyValue("module.name", "Inventory")
        .lowCardinalityKeyValue("module.invocation-type", "bean")
        .observe(() -> {
            // Illustrative work; business logic intentionally omitted.
        });
}
~~~

Because values come from a finite module set, a standard metric handler can create series grouped by those three labels. However, the code above is a **separate custom observation named `shop.demo.module`**; it is not a Spring Modulith auto-detected module span and should not be added to already-instrumented production paths just to double-count calls.

When leveraging framework telemetry, prefer the observations created by Spring Modulith when calls cross eligible module APIs.

## 10. Verifying Cardinality with Real Data

### 10.1. Four Numbers to Track

In your observability system, monitor four levels:

1. **Actual application module count:** from the build's module graph/documentation.
2. **Distinct `module.identifier` count observed:** within a specific time window and data source.
3. **Count of `(module.identifier,module.name)` pairs:** catches the same identifier having multiple names from rolling upgrades or config changes.
4. **Series count per metric name and full tag combination:** this directly impacts the metrics backend.

A system with 12 modules, 12 identifiers, and 13 identifier/name pairs after a rename can be completely normal. Conversely, 12 identifiers where one metric has 500,000 series points to **another tag** causing the explosion.

### 10.2. Pseudo-Queries for Verification

The expressions below illustrate **concepts**, not standard syntax for PromQL, Grafana, or a specific backend:

~~~text
unique_module_ids = COUNT_DISTINCT(module.identifier)

unique_module_names = COUNT_DISTINCT(module.name)

unique_module_pairs =
    COUNT_DISTINCT( (module.identifier, module.name) )

series_per_metric =
    COUNT_DISTINCT( (metric_name, all_metric_tag_values) )
~~~

When evaluating, always scope by `service`, `environment`, and time window. Do not aggregate numbers from 50 services and compare them against the module count of a single service.

### 10.3. Inspecting Tags Actually Present in MeterRegistry

Below is a **Java diagnostic snippet** to list module pairs appearing in currently registered meters. It does not return every module in the architecture, because a module that has not emitted metrics yet may have no meters.

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

class ModuleTagInspector {

    static Set<String> observedModulePairs(MeterRegistry registry) {
        return registry.getMeters().stream()
            .map(Meter::getId)
            .filter(id -> id.getTag("module.identifier") != null)
            .map(id -> id.getTag("module.identifier") + " / " +
                Objects.toString(id.getTag("module.name"), "<missing>"))
            .collect(Collectors.toSet());
    }
}
~~~

**Notes on interpretation:**

- This is the set of **pairs registered in the JVM**, not the series count stored in Prometheus or another backend.
- Meters may be created **lazily** on first execution, so an uninvoked module might not appear yet.
- The filter in this example picks every meter carrying `module.identifier`; if analyzing only event metrics, filter by metric name as well.
- The code shows data actually placed into the registry by framework/tagging; it does not prove spans were exported successfully.
- Do not run this inspector at high polling frequency on a large registry; it suits diagnostics or controlled tests.

### 10.4. Reconciling Module Graph with Metric Labels

Suppose `/actuator/modulith` describes 10 modules while the inspector only sees 6 module pairs. Plausible hypotheses:

- Four modules were not exercised in the flows that ran.
- Some modules have no event publications or instrumented API entries.
- Observations may not produce corresponding meters due to handler/configuration setup.
- Names/keys were customized or not exported by the registry in the way the inspector expects.
- The meter set was not observed long enough, or the application is running a different version.

Do not immediately conclude “4 modules are missing” from a pair-count mismatch alone; compare **the same instance, revision, and measurement scope**.

## 11. Protect Cardinality by Design First, Then Technical Limits

### 11.1. Design Rules to Prioritize

- Keep `module.identifier` as a **module identifier**; never assign `orderId` or `tenantId` to it.
- Keep `module.name` aligned with module metadata; avoid concatenating dynamic request strings.
- Only add labels with **defined value sets** that serve real queries/alerts.
- Normalize external values using enums/whitelists: use `OTHER` for unknown values.
- Document label semantics, ownership, and release lifecycle.
- Compute cardinality across the **combination of all tags**; remember common tags and resource labels.
- Never put PII, payment tokens, emails, or unique business IDs into meter tags.

### 11.2. Example Normalizing a Business Tag

Suppose an application adds `sales.channel` to the `OrderSubmitted` event metric. Instead of passing a raw String as a label:

~~~java
static String safeChannel(String raw) {
    if (raw == null) {
        return "OTHER";
    }

    return switch (raw.trim().toUpperCase(java.util.Locale.ROOT)) {
        case "WEB" -> "WEB";
        case "STORE" -> "STORE";
        case "PARTNER" -> "PARTNER";
        default -> "OTHER";
    };
}
~~~

Normalization guarantees `sales.channel` has at most four values under this policy. It does not alter `module.identifier` or `module.name` metadata, which reflect architecture.

### 11.3. MeterFilter.maximumAllowableTags as a Defensive Layer

Micrometer provides `MeterFilter.maximumAllowableTags(...)` to cap the number of values for a tag across a meter group. Illustrative example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

void addDefensiveLimit(MeterRegistry registry) {
    registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
            "module.events.published",
            "module.identifier",
            64,
            MeterFilter.deny()
        )
    );
}
~~~

This example caps `module.identifier` at **64 distinct values** on meters whose names start with the specified prefix. It is a **guardrail** in an illustrative setting; 64 is not a universal default recommendation for every system.

**Limitations to understand:**

- Once the threshold is exceeded, `MeterFilter.deny()` can reject new meters: you will **lose part of your telemetry** without fixing the root cause of mislabeling.
- Capping a single tag does not guarantee low total series count when other tags have many values.
- Register the filter **early before meters are created** and check how `MeterRegistry` is initialized in your Spring Boot setup.
- Set thresholds based on expected module count, expansion plans, and migration overlap; monitor when the guardrail triggers.
- Prioritize **fixing label sources and normalization**, using meter filters as the final safety net.

Micrometer documentation also provides tools for inspecting/detecting high-cardinality tags. They provide supporting evidence when abnormal series growth is suspected.

## 12. Estimating a Cardinality Budget

A straightforward assessment workflow for a specific metric:

1. List all tags that can appear on the meter, **including Spring Modulith default tags** and common tags added by the registry/exporter.
2. Classify each tag as **fixed set**, **grows per release**, **grows per instance**, or **grows with business entities**.
3. Identify tag pairs with **dependent relationships**; e.g., name usually depends on identifier within a revision.
4. Estimate an upper bound on **valid combinations** instead of multiplying every cardinality independently.
5. Measure actual series count on the backend for the same time window, environment, and metric name.
6. Set budgets and alerts for new series count, dynamic labels, or abnormal growth rates.
7. When exceeding the budget, investigate whichever tag is generating extra values rather than hastily removing `module.identifier`.

### 12.1. Illustrative Calculation

An application runs in 2 environments; each environment has 4 instances. The codebase has 12 application modules, each with 1 name; instrumentation classifies at most 2 invocation types.

The illustrative upper bound for `(environment,instance,module.identifier,module.name,invocation-type)` is:

\[
2\times4\times12\times2=192.
\]

If `sales.channel` with 4 values is added **and every combination occurs on the same metric**, the upper bound becomes:

\[
192\times4=768.
\]

However, if only event publication metrics carry `sales.channel`, while module invocation metrics do not, **do not apply 768 to every metric**. Calculate separately for each metric name and its actual tag set.

If `orderId` with 100,000 values is added, series counts can explode. The solution is never using transaction IDs as low-cardinality tags, even when `module.identifier` and `module.name` remain low cardinality.

## 13. Common Misconceptions

### 13.1. “Low cardinality means the counter rarely increments”

False. A series carrying `module.identifier=orders` can count millions of event publications. **Counter value** and **series count** are two different quantities.

### 13.2. “10 identifiers and 10 names definitely means 100 series”

False. If each identifier maps to one name in the running release, there are only about 10 **valid pairs**. Count actual combinations rather than mechanically multiplying dependent tags.

### 13.3. “Using module.name as a business key is safe”

Not guaranteed. Module names can change; technical names can also change due to refactoring or detection config updates. For long-term historical storage, maintain mapping and migration policies.

### 13.4. “Low-cardinality keys never increase cost”

False. Even with just 10 values, it is still a classification dimension. Combined with event types, instances, environments, statuses, or other tags, total series still multiply. “Low” means reasonably bounded, **not free**.

### 13.5. “If something is high-cardinality, put it in metrics and the framework handles it”

False. Micrometer designates high-cardinality metadata for signals like tracing; standard meter handlers avoid adding it to meter tags. When custom code directly calls `Counter.Builder.tags(...)` with a business ID, the framework does not magically make that ID safe.

### 13.6. “Every module must appear in metrics if the app is healthy”

False. The module graph describes structure; metrics and spans describe instrumented and collected runtime activity. A module that has not emitted events or received observed API calls may not show up on dashboards.

### 13.7. “Module span count equals request count”

False. One request may traverse multiple modules or emit multiple spans; sampling can drop traces in the backend. An event may also be processed via retries or asynchronously. Invocation metrics/traces should not be interpreted as unique transaction counts without a matching measurement definition.

### 13.8. “Appending orderId to module.name makes investigation easier”

In the short term you might see granular values, yet it corrupts `module.name` semantics and causes cardinality explosion. Use access-controlled **trace/log correlation** for business IDs, and keep module tags for architectural grouping.

## 14. Troubleshooting Scenario: Series Grow 200x While Module Count Is Unchanged

Suppose a `shop-service` has 15 modules. After a new release, active metric series jump 200x, while Actuator still lists 15 modules.

Investigation workflow:

1. **Confirm measurement scope:** which metric's series increased, in which environment, across how many instances? Did retention or scrape targets change?
2. **Compare tag sets pre/post release:** did `module.identifier` gain thousands of values or stay around 15? Was `module.name` concatenated with a dynamic ID?
3. **Inspect customizers:** is `ModulithEventMetricsCustomizer` pulling `event.orderId()`, `event.customerId()`, or raw input as a tag?
4. **Inspect common tags and resource labels:** did the deployment scale instances or add a revision/dynamic route tag?
5. **Recompute combination counts:** examine which tags actually co-occur on a single metric name, not just each tag in isolation.
6. **Fix the offending tag source:** replace dynamic data with finite groups while preserving the two architecturally meaningful module tags.
7. **Re-verify in staging:** run representative traffic scenarios, measure series count, and confirm dashboards/alerts retain their meaning.
8. **Monitor post-deployment:** old series may persist until backend retention expires; fixing code does not delete historical data immediately.

### Decision Flowchart

~~~mermaid
flowchart TD
    A["Abnormal series growth"] --> B{"New values in module.identifier?"}
    B -->|"Yes"| C["Check refactoring, multi-service/release,\ncustom convention, or wrong tag"]
    B -->|"No"| D{"New variants in module.name?"}
    D -->|"Yes"| E["Check renames, display names,\ntags concatenated with dynamic data"]
    D -->|"No"| F["Inspect all tags on the growing metric"]
    F --> G{"Tag with orderId/userId/URL?"}
    G -->|"Yes"| H["Remove dynamic IDs from metric tags;\nuse finite groups"]
    G -->|"No"| I["Check instances, releases, event types,\ncommon tags, and exporter"]
    C --> J["Re-measure label sets in staging"]
    E --> J
    H --> J
    I --> J
~~~

Key takeaway from this scenario: **if module count did not change, the series growth likely comes from another tag**; there is no need to strip useful module metadata.

## 15. Dashboard and Metric Tag Design Checklist

- [ ] Defined metric name, data source, environment, and observation window.
- [ ] Understood `module.identifier` as the application module identifier per current architecture.
- [ ] Understood `module.name` as the module name, which may change across releases.
- [ ] Reconciled module count in the module graph/Actuator against collected module tags.
- [ ] Checked for near one-to-one tag correlations to avoid wrongly multiplying cardinality.
- [ ] Accounted for `module.invocation-type`, `module.event.type`, and other actual tags.
- [ ] Established rules to separate service/environment when multiple apps share a telemetry backend.
- [ ] Accounted for rolling/canary deployments and module renames.
- [ ] Never overwritten `module.identifier` or `module.name` with per-request data.
- [ ] Never placed `orderId`, `eventId`, `traceId`, emails, or payment tokens into metric tags.
- [ ] Enforced limits/whitelists on business tags added by customizers.
- [ ] Measured actual backend series counts, not just theoretical estimates.
- [ ] Configured alerts for abnormal cardinality growth or new series bursts.
- [ ] If using `MeterFilter`, understood the trade-off of **denying new meters** past the cap.
- [ ] Ensured dashboards and reports do not misinterpret module spans/event publications as completed business transactions.

## 16. Self-Practice Exercises

1. **Definition:** A metric has 7 values for `module.identifier` and 7 values for `module.name`. When is the label set count 7, and when could it exceed 7?
2. **Calculation:** There are 9 modules, each with one name, 2 invocation types, and 3 environments. Estimate the upper bound of label sets across those dimensions if every combination occurs.
3. **Engineering:** Why does `OrderSubmitted` publication count growing from 1,000 to 1,000,000 not automatically increase the cardinality of `module.identifier`?
4. **Refactoring:** An old release used identifier `checkout`, and the new release uses `orders`. What extra metadata is needed for dashboards to interpret the transition correctly?
5. **Data reading:** Actuator lists 12 modules, yet metrics only show 8 module identifiers. Give at least four plausible reasons.
6. **Tag design:** An engineer appends `orderId` to `module.name` to distinguish transactions. Write a critique covering semantics, cardinality, security, and alternatives.
7. **Measurement:** Multiple services each have a `payments` module. A dashboard filters only by `module.identifier=payments`; how could the data be misinterpreted?
8. **Budget:** An event metric spans 10 modules, 5 event types, and a `sales.channel` tag with 4 values. Calculate the upper bound when every valid combination occurs, then explain why this bound may exceed actual series count.
9. **Reconciliation:** When `module.name` changes across two releases while `module.identifier` stays the same, how do per-tag and tag-pair cardinalities change within a retention window spanning both releases?
10. **Defensive limit:** `MeterFilter.maximumAllowableTags(...)` can block creating new meters beyond a threshold. Why is this a last line of defense and why must alerts fire when triggered?
11. **Traces:** Why is `module.method` placed in the high-cardinality group for Module Entry Spans even though the number of methods in a build is finite?
12. **Business semantics:** Why are metrics with `module.identifier=payments` and `module.name=Payments` insufficient to prove a payment committed or was not processed twice?

## 17. Summary

`module.identifier` and `module.name` **usually have low cardinality** because their values follow the **set of application modules defined by the application's architecture**, rather than varying per request or business entity. Within a single deployment, each identifier normally corresponds to one name, so the actual number of pairs is close to the **number of modules**, not the product of two independent value sets.

This is why Spring Modulith places them in the **low-cardinality keys** group for Module Entry observations and event publication metrics. They support analyzing inter-module interactions, verifying the module graph, and categorizing telemetry with architecturally meaningful labels.

However, low cardinality **does not guarantee low total series count** if the application adds dynamic tags, mixes multiple services or releases, or uses custom conventions that misuse identifier/name. Calculate **actual label combinations**, govern business tags, monitor cardinality in the backend, and keep business IDs in proper correlation mechanisms rather than metric labels.

### References

1. [Spring Modulith — Production-ready Features: Observability Spans, Event Metrics, and Low Cardinality Keys](https://docs.spring.io/spring-modulith/reference/production-ready.html).
2. [Spring Modulith Javadoc — ModulithObservations.LowKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html).
3. [Spring Modulith Javadoc — ModulithObservations.HighKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html).
4. [Micrometer — Observation Introduction: low and high cardinality](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).
5. [Micrometer — Observation Components: metric handlers and key-values](https://docs.micrometer.io/micrometer/reference/observation/components.html).
6. [Micrometer — High Cardinality Tags Detector and MeterFilter](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html).
7. [Spring Boot — Metrics and Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
