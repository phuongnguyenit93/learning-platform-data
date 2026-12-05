# Reconciling the Runtime Graph with Architectural Design in Spring Modulith

## 1. Problem: Does the Running Application Still Match the Designed Architecture?

A Spring Boot system applying **Spring Modulith** might be partitioned into application modules such as `ordering`, `inventory`, and `notification`. During design, the development team agrees:

- `ordering` is allowed to use `inventory`'s API to reserve stock.
- `notification` is allowed to listen to the `OrderPlaced` event published by `ordering`.
- `ordering` must not call `notification`'s beans directly; this interaction must go through events to reduce coupling.

However, after several development iterations, a developer might accidentally inject `NotificationService` into `OrderService`. The application may still run and return valid results, yet module boundaries have drifted from the design decision. How do we detect such drift before or after deployment?

**Reconciling the runtime graph with architectural design** is the process of taking the module model recognized by Spring Modulith in the **running application**, normalizing it into dependency vertices/edges, and comparing it against the expected graph. Then, architectural tests and runtime telemetry are used to assess both **structural validity** and **operational behavior**.

> **Important distinction:** The “runtime” graph from Spring Modulith Actuator is the **structural model exposed while the application runs**; it is not a graph that automatically records every ongoing method call. To see a request's path, you need traces/spans; to count and measure trends, you need metrics.

## 2. Three Layers of Evidence That Must Sit Side by Side

In practice, the word “graph” can refer to different things:

| Evidence layer | Source | Description | Best answers the question |
| --- | --- | --- | --- |
| **Expected architectural graph** | ADRs, design diagrams, module conventions, `@ApplicationModule(allowedDependencies=…)` | Boundaries and **permitted edges** | “Which module is allowed to depend on which module?” |
| **Module graph of the deployed build** | `ApplicationModules`, `/actuator/modulith`, `Documenter` docs of the exact build | Modules and **dependencies detected by the framework** from application code | “Which dependencies does the running build currently have?” |
| **Observed execution graph** | Tracing backend, module entry spans, HTTP/database spans, correlated logs | Steps actually instrumented in observed requests/events | “Where did this request go, and which step was slow or failed?” |

A **dependency edge** in the module graph can exist even when no request executes the corresponding call today. Conversely, a trace lacking a span is insufficient to conclude the application did not run through that module: it could be due to sampling, missing instrumentation, or lost context.

Spring Modulith adds an architectural perspective to Spring Boot: the module graph shows **structure**, Actuator exposes structure in the running build, event metrics provide visibility into **event traffic**, and tracing plus context propagation connect the **observed chain of work**.

```mermaid
flowchart TD
    A["Design / ADR<br/>expected graph"] --> D["Compare edges and boundaries"]
    B["Running application<br/>GET /actuator/modulith"] --> D
    C["ApplicationModules.verify()<br/>architecture tests"] --> D
    D --> E["Discrepancies to investigate"]
    E --> F["Source code, module API,<br/>change history"]
    G["Metrics, traces, event publications"] --> H["Verify operational behavior"]
    F --> H
```

## 3. Modeling the Graph for Comparison

### 3.1. Vertices, edges, direction, and dependency types

The application graph can be represented as:

\[
G=(V,E)
\]

Where:

- `V` is the set of **application module identifiers** such as `ordering`, `inventory`, `notification`.
- `E` is the set of **directed dependency edges**, optionally annotated with interaction type. We write `(source, target, type)`; for example `(ordering, inventory, USES_COMPONENT)`.
- Edge `ordering → inventory` means **ordering has a dependency on inventory**, not that inventory calls back to ordering.

In Module Actuator JSON, edges are stored under `dependencies[]` **of the source module**. Each entry has `target` and a `types` array; a pair of modules can have multiple dependency types.

Types described by Spring Modulith include:

| `types[]` | Meaning | How to interpret during architectural reconciliation |
| --- | --- | --- |
| `DEFAULT` | Ordinary Java type reference | Check whether using another module's type stays within public APIs |
| `USES_COMPONENT` | Uses a Spring component/bean belonging to another module | Check call direction and bean coupling |
| `EVENT_LISTENER` | Dependency caused by listening to an application event | Check event/listener linkage between modules |

**Important:** `EVENT_LISTENER` is a **relationship in the dependency model**; it does not prove the listener processed an event successfully. Neither `DEFAULT` nor `USES_COMPONENT` carries call counts, latency, or error data.

### 3.2. Expected design

Suppose the team agreed on the following graph (arrows denote dependencies):

```mermaid
flowchart LR
    O["ordering"] -->|"USES_COMPONENT"| I["inventory"]
    N["notification"] -->|"EVENT_LISTENER"| O
```

We have the expected edge set:

```text
ordering      inventory      USES_COMPONENT
notification  ordering       EVENT_LISTENER
```

This is a simplified design for learning comparison; in real systems, **the same pair of modules can have multiple `types`**, so it must be clearly decided whether to verify *source-target pairs* or *source-target-type* triples.

### 3.3. Graph detected in the running build

After deployment, `GET /actuator/modulith` returns illustrative JSON:

```json
{
  "inventory": {
    "basePackage": "com.example.shop.inventory",
    "displayName": "Inventory",
    "dependencies": []
  },
  "ordering": {
    "basePackage": "com.example.shop.ordering",
    "displayName": "Ordering",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      },
      {
        "target": "notification",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "notification": {
    "basePackage": "com.example.shop.notification",
    "displayName": "Notification",
    "dependencies": [
      {
        "target": "ordering",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

In addition to the two expected edges, this graph contains **`ordering → notification [USES_COMPONENT]`**.

```mermaid
flowchart LR
    O["ordering"] -->|"per design<br/>USES_COMPONENT"| I["inventory"]
    N["notification"] -->|"per design<br/>EVENT_LISTENER"| O
    O -. "unplanned edge<br/>USES_COMPONENT" .-> N
```

If `ordering` is supposed to obey the rule of communicating only asynchronously via events with notification, this is a **deviation requiring investigation**. However, the JSON **only reveals the detected model**; to find the class or method causing the edge, inspect the source code or detailed dependency analysis output.

## 4. Reading Data Accurately from Module Actuator

### 4.1. Enabling the endpoint

When a project uses `spring-modulith-starter-insight` or `spring-modulith-actuator` alongside a compatible Spring Boot Actuator, the endpoint with ID `modulith` can be exposed over the web. In a practice environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, modulith, metrics
```

Run:

```bash
curl -sS http://localhost:8080/actuator
curl -sS http://localhost:8080/actuator/modulith
```

`GET /actuator` is the discovery document listing Actuator links; `GET /actuator/modulith` is the actual **module map**. Base path, port, and access permissions may vary by application configuration. In production, the endpoint can expose internal packages and dependencies, so restrict access per operational security policies.

### 4.2. JSON is not a list of executed calls

According to the Spring Modulith schema, the root JSON is an object with **dynamic keys named after modules**:

| Field | Role when building the graph |
| --- | --- |
| `$.{moduleName}` | Technical name/identifier of a module, corresponding to a vertex |
| `displayName` | Display label; should not be used as the identifying comparison key |
| `basePackage` | Helps verify the root package or changes in module detection |
| `dependencies[].target` | Target module name of an outgoing edge |
| `dependencies[].types[]` | One or more dependency types for that edge |
| `parent`, `nested` | Additional metadata when nested modules exist; may be absent depending on case |

For example, `inventory.dependencies = []` means **inventory has no outgoing dependencies detected in this response**. It does not negate that `ordering` depends on inventory. To find **incoming dependencies** into inventory, iterate through dependencies of all other modules.

Do not use `displayName` or JSON key order to establish module identity. Module keys, `target`, and dependency types are the proper fields for structural comparison.

## 5. Step-by-Step Reconciliation Workflow

### Step 1 — Lock down comparison scope and version

Before concluding two graphs differ, establish:

- Which **architectural version** (ADR/release) the expected design applies to.
- Which **artifact/build** the running instance uses; if multiple instances are deployed, which instance is being queried.
- Whether the Spring Boot base package and **module detection** configuration match across test, build, and production.
- Whether `@ApplicationModule`, named interfaces, nested modules, open modules, or custom package detection are used.

If module detection configuration is declared **only in test sources**, the production app can recognize modules differently from tests. Customizations meant for Actuator/observability must reside on the runtime classpath.

Renaming a module from `sales` to `ordering` can create a large diff even when architectural intent remains nearly identical. When comparing across multiple releases, record an approved **rename mapping**; never assume any new name represents the same module just because its package looks similar.

### Step 2 — Normalize the expected graph into edges

Designs may live in Mermaid diagrams, PlantUML, ADRs, or Canvas docs. For automated comparison, convert the governed portion into a **source → target → type** edge list, for example:

```text
notification    ordering      EVENT_LISTENER
ordering        inventory     USES_COMPONENT
```

This is illustrative tab-separated table data. In real work, state the **comparison policy** explicitly:

- **Exact graph:** modules and edges must match the approved snapshot completely, useful for catching every change.
- **Allowed-edge policy:** rejects edges outside the permitted set, while tolerating **planned design edges that have not appeared yet** if features are still unimplemented.
- **Boundary policy:** enforces limits such as no cycles, no internal package dependencies, and adherence to `allowedDependencies`, even as the specific graph evolves.

Do not label every “missing” edge an architectural error if the design diagram only expresses **permitted** relationships, because “permitted” does not mean “mandatory to exist”.

### Step 3 — Normalize the running build's graph

On systems with `jq`, edges can be extracted from Module Actuator JSON. The following command example targets Bash or compatible shells:

```bash
curl -fsS http://localhost:8080/actuator/modulith |
  jq -r '
    to_entries[]
    | .key as $source
    | .value.dependencies[]?
    | .target as $target
    | .types[]?
    | [$source, $target, .] | @tsv
  ' | LC_ALL=C sort -u
```

With the JSON from section 3, the output is:

```text
notification    ordering      EVENT_LISTENER
ordering        inventory     USES_COMPONENT
ordering        notification  USES_COMPONENT
```

How this works:

1. Iterate over each **source module key** via `to_entries[]`.
2. Iterate over each `dependencies[]` item and take `target`.
3. **Flatten** all `types[]` values into separate rows.
4. Sort and deduplicate so comparison is independent of JSON key order.

This is an example of extracting **typed edges**. If you only care about coupling between two modules, you can compare `source-target` alone; if the goal is to enforce a decision like “call bean vs. listen to event”, **keep `type`**, as in the ordering/notification scenario.

### Step 4 — Compute unexpected and missing edge sets

Let `E_design` be the expected design edge set and `E_runtime` be the edge set from the running build. We can compute:

\[
E_{\text{unexpected}} = E_{\text{runtime}} \setminus E_{\text{allowed}}
\]

\[
E_{\text{missing}} = E_{\text{required}} \setminus E_{\text{runtime}}
\]

Where:

- `E_allowed` are **permitted** edges.
- `E_required` are **mandatory** edges, if specified by design.
- `E_unexpected` detects unplanned dependencies.
- `E_missing` is meaningful only when the design requires a relationship to actually exist.

In the example, the unplanned edge is `(ordering, notification, USES_COMPONENT)`. The other two design edges remain present.

| Edge | Expected architecture | Running build graph | Assessment |
| --- | --- | --- | --- |
| ordering → inventory [USES_COMPONENT] | Allowed | Present | Match |
| notification → ordering [EVENT_LISTENER] | Allowed | Present | Match |
| ordering → notification [USES_COMPONENT] | Disallowed | Present | **Deviation to address** |

If using `diff` on two normalized edge files, both files must share the exact same format, sort order, and module naming convention:

```bash
diff -u expected-edges.tsv runtime-edges.tsv
```

The diff command here is an **illustrative project workflow example**, and does not require creating TSV files just while reading this lesson. In CI, generate both edge sets from agreed sources and fail the job when a forbidden edge appears.

### Step 5 — Investigate and classify each discrepancy

Not all discrepancies are handled the same way:

| Case | Investigation question | Resolution direction |
| --- | --- | --- |
| Edge outside permitted list | Which class depends on the target module? Does it call an internal API? | Fix coupling, route via API/event, or update design decision after review |
| Cycle `A → B → A` appears | Why are two modules mixing responsibilities or calling each other? | Split module, invert dependency, extract API, or use an appropriate event |
| A module disappears after deployment | Is the code/package inside the running artifact? Does module detection differ across environments? | Check root package, build artifact, and module detection config |
| `USES_COMPONENT` switched to `EVENT_LISTENER` | Was moving from synchronous to asynchronous intentional? | Confirm contract, transaction, and data consistency requirements |
| `basePackage` or module identifier changed | Was the refactor/rename approved? | Update mappings, docs, and dependency policies |
| Graph matches design yet business flow is slow | Is there a bottleneck inside a module or in DB/broker communication? | Use metrics/traces/logs for runtime investigation |

**Priority rule:** verify the running artifact before assuming source code on the current branch matches production; if they are two different builds, differing graphs are expected.

## 6. Verifying with Spring Modulith's Own Mechanisms

### 6.1. `ApplicationModules.verify()` tests

Spring Modulith provides an API to verify key module model constraints, including:

1. No **dependency cycles** between application modules.
2. Outgoing module dependencies go through valid **API packages** (with special rules for open modules).
3. Adherence to allowed dependency lists if `@ApplicationModule(allowedDependencies = …)` is declared.

JUnit 5 test example:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void modulesFollowBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Here `ShopApplication` is the Spring Boot application class placed in an appropriate root package. The test assumes required Spring Modulith test/core dependencies are configured. If module detection rules are customized, ensure that same configuration applies consistently at runtime.

**Scope of `verify()`:** verifies the **architectural rules Spring Modulith knows about**. If the team only has an unwritten decision such as “ordering must never call notification”, without expressing it as a constraint, `verify()` passing **does not guarantee** the graph matches the team's specific design.

### 6.2. Using `allowedDependencies` to encode design decisions

In the `ordering` module's package, you can declare which modules it is allowed to depend on:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.ordering;
```

The snippet above is the content of `package-info.java`. When `ordering` accidentally depends on `notification`, `ApplicationModules.verify()` will have grounds to report an allowed-list violation.

In large projects with **named interfaces**, the dependency syntax can take the form `moduleName::namedInterface`. Verify the exact named interface contract and never treat internal package references as valid.

`allowedDependencies` is a **dependency permission policy**, not a list of “edges guaranteed to appear”. A module can be allowed to call inventory without actually having a dependency on inventory in a given build.

### 6.3. Using `Documenter` to check drift from design diagrams

Spring Modulith `Documenter` can generate documentation from `ApplicationModules`, such as PlantUML diagrams of all modules and Module Canvases. Example run in a test/build pipeline (assuming `spring-modulith-docs` is on the test classpath):

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void generateModuleDiagram() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeModulesAsPlantUml();
    }
}
```

The diagram is generated from the **model detected from the code of the test build**; Actuator JSON comes from the **model of the running build**. They should agree if built from the same artifact and detection rules. If they differ, check versions, classpath, package scanning, configuration, and deployment scope before blaming an architectural bug.

A `Documenter` diagram is **auto-generated documentation**, whereas an ADR diagram is the **intended design**. Review differences and update the ADR when new architectural decisions are made, rather than blindly accepting every new edge just because the tool drew it.

## 7. Confirming Runtime Behavior with Telemetry

Suppose the running build's module graph shows `ordering → inventory`. This dependency **can exist in source code**, yet it does not prove that call happened during the latest order request. To verify execution:

1. Trigger an order request with a correlation identifier.
2. In a system with Spring Modulith observability and a tracing exporter enabled, locate the corresponding trace.
3. Inspect module entry spans, module names, durations, and parent/child relationships.
4. Monitor Timers/Counters or event metrics for aggregate trends.
5. If interactions go through asynchronous events, check **context propagation**, event publication status, and listener outcomes before concluding the flow completed.

Fields such as `module.identifier`, `module.name`, `module.invocation-type`, or `module.method` can help correlate module spans with the architectural graph when corresponding instrumentation is enabled.

```mermaid
flowchart TD
    A["Actuator Graph: ordering → inventory"] --> B["Dependency edge present in model"]
    C["Order request"] --> D["Trace: ordering span → inventory span"]
    D --> E["Observed call<br/>in sampled request"]
    F["Metrics / event publication"] --> G["Traffic and status<br/>per measurement mechanism"]
    B --> H["Reconcile findings"]
    E --> H
    G --> H
```

Limitations to keep in mind:

- **No span** does not mean **no call**: tracing bridges, exporters, sampling, or instrumentation at that point might be missing.
- **Having a span** does not prove all other dependencies are valid: you only see operations that were observed.
- **An increasing event publish counter** does not prove all listeners succeeded; to confirm completion, inspect the corresponding event publication/handler state.
- **Trace context across `@Async`, executors, or brokers** is not always propagated automatically. If traces break, configure capture/restore or inject/extract according to your stack.
- Do not attach `orderId`/`customerId` as metric tags: high cardinality explodes time series; sensitive values should also not be propagated indiscriminately via trace attributes/baggage.

This combination is especially helpful when **the graph matches architecture yet runtime still fails**: architectural tests only verify boundaries, while traces/metrics help pinpoint slow or failing components.

## 8. Designing a Continuous Verification Workflow

### 8.1. In pull requests and CI

On every change affecting application modules:

1. Run `ApplicationModules.verify()` with declared `allowedDependencies`/named interfaces rules.
2. Generate module graph docs via `Documenter` or export metadata from `ApplicationModules` for that exact build.
3. Compare the graph against the expected policy/edges maintained by the architecture team.
4. If an edge is added, require an explanation: intentional design or accidental coupling?
5. Update ADRs/expected diagrams once new architecture is reviewed and approved.

To avoid noise, do not compare by JSON element order or diagram pixel images; normalize **module IDs, directed edges, and dependency types**.

### 8.2. After deployment

For a running release:

1. Confirm revision/build to ensure you are comparing **the right target**.
2. Read `GET /actuator/modulith` over the secured endpoint.
3. Reconcile against the approved graph for the same release; report **added/removed modules, added/removed edges, and type changes**.
4. Route discrepancies to module owners to inspect code and design decisions.
5. During incident investigation, tie the graph to module spans, metrics, and log correlation for affected requests.

Checking **one instance** does not prove all other instances are identical. In rolling deployment environments, multiple versions can run concurrently; compare within the same artifact version or split reports by version.

## 9. Common Mistakes When Comparing Graphs

| Symptom | Common pitfall | How to handle |
| --- | --- | --- |
| `inventory.dependencies=[]` | Concluding nobody uses inventory | Iterate dependencies of all modules to find incoming edges |
| `EVENT_LISTENER` seen | Concluding the listener finished processing events | Inspect the event publication registry, logs, and event metrics separately |
| Module graph matches design | Concluding there are no runtime bugs or API boundary mistakes | Run `verify()` and reconcile traces/metrics with real scenarios |
| No module span in trace | Concluding the dependency does not exist | Check instrumentation, sampling, propagation, and endpoint graph |
| Extra `USES_COMPONENT` outside design | Ignoring it because code compiles and runs | Audit injection/call sites and encode `allowedDependencies` |
| Matching modules by `displayName` | Graph diff reports false renames | Compare module technical keys; keep intentional rename mappings |
| Comparing two runs from different releases | Treating the diff as a bug | Pin build/revision, Spring Modulith version, and module detection |
| Comparing PlantUML diagram images | Seeing diffs from layout even when edges did not change | Compare normalized edge sets; use diagrams for human review |
| Design permits an edge absent at runtime | Calling every missing edge an error | Distinguish *allowed* edges from *required* edges |
| Edge has multiple `types` | Ignoring the second element and misjudging coupling | Flatten `types[]` or process the entire set of values |

## 10. Self-Check Exercise

Suppose the design specifies:

```text
ordering       inventory       USES_COMPONENT
notification   ordering        EVENT_LISTENER
payment        ordering        EVENT_LISTENER
```

The running build's graph contains:

```text
ordering       inventory       USES_COMPONENT
ordering       payment         USES_COMPONENT
notification   ordering        EVENT_LISTENER
payment        ordering        EVENT_LISTENER
```

Answer for yourself:

1. Which edge is outside the design? Why does that edge's direction matter?
2. If the design only lists allowed edges, are any “required” edges missing?
3. If `ApplicationModules.verify()` still passes, what declaration or policy must be added to catch the unplanned edge?
4. If a payment request fails while the module graph matches the design completely, which telemetry helps investigate the root cause?

**Suggested answer:** `ordering → payment [USES_COMPONENT]` is outside the permitted list. `payment → ordering [EVENT_LISTENER]` points in the opposite direction and represents a different interaction type; do not conflate the two edges. You can only conclude a *required* edge is missing when policy explicitly defines mandatory edges. You can encode `allowedDependencies` on ordering or compare the graph against the allowed edge list in CI. When a payment error occurs, inspect logs/traces/spans and metrics rather than checking only the graph.

## 11. Conclusion

Reconciling the runtime graph with architectural design in Spring Modulith is the practice of **comparing the dependency model of the running Spring Boot build against agreed module rules**, then verifying discrepancies with code, tests, and operational data.

A sustainable approach consists of four layers:

- **Design:** explicitly state modules, allowed/forbidden/mandatory dependencies, and API boundaries.
- **Detection:** extract the graph from `ApplicationModules` or `/actuator/modulith` of the exact artifact, normalizing directed edges and `types`.
- **Verification:** use `ApplicationModules.verify()`, `allowedDependencies`, and compare the graph against approved policy.
- **Operational observation:** use spans/traces, Actuator metrics, event publications, and context propagation to verify actually observed interactions.

**Goal to aim for:** know precisely where the graph changed, whether that change is permitted, and which interaction is causing errors or latency while the system runs. Never replace structural verification with traces of a few requests, and never replace runtime debugging with a pretty module graph.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `/actuator/modulith`, JSON structure, dependency classification, runtime observability.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`, dependency cycles, internal APIs, allowed dependency lists.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): `@ApplicationModule`, named interfaces, nested modules, and detection rules.
- [Spring Modulith — Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html): generating PlantUML diagrams and module documentation.
