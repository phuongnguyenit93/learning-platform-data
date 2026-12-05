# Drawing Module Diagrams from the JSON Endpoint

## 1. Problem: From Runtime Metadata to an Architectural Visual

In a Spring Boot application organized with **Spring Modulith**, each *application module* represents a functional area with its own API and boundaries. When an application has dozens of modules, reading each package or inspecting JSON manually is not visual enough to answer: which module depends on which, where connections concentrate, and which relationships arise through event listeners?

Spring Modulith provides the `/actuator/modulith` endpoint to export the **module structure and dependencies of the running application** as JSON. From that data, you can build a **module graph** with Mermaid or Graphviz, include it in technical documentation, and compare deployments.

This lesson belongs to the **Module graph** group of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to document application module boundaries, support architectural verification at runtime, and connect with signals like event metrics, traces, or context propagation. The JSON diagram presents **detected architectural relationships**, not a log of actual calls. Keep this clear throughout the entire conversion process.

After this lesson, you will be able to fetch JSON from the endpoint, determine edge directions accurately, draw a graph by hand, write a script to auto-generate Mermaid, handle standalone and nested modules, and verify the graph omits no information.

## 2. What Does the JSON Data from `/actuator/modulith` Contain?

According to the schema published by Spring Modulith, the JSON from the `modulith` endpoint is an **object** in which each top-level key is the **technical name of an application module**. The value for that key holds metadata and outgoing dependencies.

| JSON field | Meaning when converting to a graph |
| --- | --- |
| `{moduleName}` key | Technical identifier of the module; referenced by `dependencies.target`. |
| `displayName` | Display name of the module, suitable as a node label. |
| `basePackage` | Base package helping link the node back to source code. |
| `dependencies[]` | List of **outgoing** dependencies from the module in question. |
| `dependencies[].target` | Key of the module that the current module depends on. |
| `dependencies[].types[]` | Dependency types; may contain multiple values. |
| `parent` (optional) | Parent module if nested modules exist. |
| `nested` (optional) | Child module info, used for visual grouping if needed. |

Inside `types[]`, three documented values are:

- `DEFAULT`: ordinary type-reference dependency.
- `USES_COMPONENT`: dependency involving a Spring component/bean.
- `EVENT_LISTENER`: dependency recognized via an event listener.

**Most important rule:** if the JSON section for the `ordering` module contains `{"target":"inventory"}`, the edge must point in the direction **`ordering → inventory`**. That is the direction *current module depends on target module*. Do not flip arrows based on intuition about business flow.

For example, `notification` has a listener referencing the `OrderPlaced` type declared in `ordering`, so the dependency graph can draw `notification → ordering` labeled `EVENT_LISTENER`. Meanwhile, the business event emission flow can travel in the `ordering → notification` direction. Both diagrams carry different semantics.

## 3. Enabling the Endpoint and Saving a JSON Snapshot

### 3.1. Declaring dependencies

For a Gradle Kotlin DSL project already managing compatible Spring Boot and Spring Modulith versions:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-actuator")
    runtimeOnly("org.springframework.boot:spring-boot-starter-actuator")
}
~~~

If the application already uses `spring-modulith-starter-insight`, Spring Modulith Actuator support is included in that composite starter, so there is no need to redeclare it just to get the module graph. In Maven projects, use the two corresponding artifacts in `runtime` scope. Keep versions synchronized with the project's BOM.

Example `application.yml` for a development environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
~~~

`health` is Spring Boot's Actuator endpoint; `modulith` is Spring Modulith's endpoint. Exposing via HTTP does not replace access configuration and Spring Security; in production, restrict access because the data contains internal structural information of the application.

### 3.2. Fetching the data

Assuming the application listens on `localhost:8080` and uses the default management base path:

~~~bash
curl --fail --silent --show-error --header "Accept: application/json" \
  --output modulith.json http://localhost:8080/actuator/modulith
~~~

Or using PowerShell:

~~~powershell
Invoke-WebRequest -Uri "http://localhost:8080/actuator/modulith" -OutFile "modulith.json"
~~~

For systems with a dedicated management port or custom `management.endpoints.web.base-path`, adjust the URL accordingly. If authentication is enabled, provide credentials securely; do not hardcode tokens in documentation or committed files.

Check the HTTP status before processing. An HTML login page, `401/403` response, or error JSON **is not a module graph payload**.

## 4. A Consistent JSON Example for Practice

Consider an e-commerce application with five modules: `inventory`, `notification`, `ordering`, `payment`, and `reporting`. This is an **illustrative example**, not data captured from a real application:

~~~json
{
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "notification": {
    "displayName": "Notification",
    "basePackage": "com.example.shop.notification",
    "dependencies": [
      {
        "target": "ordering",
        "types": ["EVENT_LISTENER"]
      }
    ]
  },
  "ordering": {
    "displayName": "Ordering",
    "basePackage": "com.example.shop.ordering",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      },
      {
        "target": "payment",
        "types": ["DEFAULT", "USES_COMPONENT"]
      }
    ]
  },
  "payment": {
    "displayName": "Payment",
    "basePackage": "com.example.shop.payment",
    "dependencies": []
  },
  "reporting": {
    "displayName": "Reporting",
    "basePackage": "com.example.shop.reporting",
    "dependencies": []
  }
}
~~~

From this data, we determine:

1. There are **5 modules** because the JSON has 5 top-level keys.
2. There are **3 directed dependency pairs**: `notification → ordering`, `ordering → inventory`, and `ordering → payment`.
3. `ordering → payment` has **2 dependency types**; keep both labels rather than taking only `types[0]`.
4. `inventory` and `payment` have no outgoing dependencies, yet still have incoming edges.
5. `reporting` has neither outgoing dependencies nor incoming edges; it **must still appear on the graph**.

## 5. Drawing by Hand with Mermaid

Map inputs to Mermaid according to the table:

| JSON | Mermaid | Interpretation |
| --- | --- | --- |
| Each module key | A node | Create all nodes first, even those with `dependencies: []`. |
| `displayName` | Node label | Display a human-readable name. |
| `dependencies[].target` | Edge `source --> target` | `source` is the module holding the current dependency element. |
| `dependencies[].types[]` | Label on the edge | May contain multiple types; join them with commas. |
| `parent`/`nested` | Optional `subgraph` group | Hierarchy relationship; does not automatically create a dependency edge. |

Corresponding diagram:

~~~mermaid
flowchart LR
    inventory["Inventory"]
    notification["Notification"]
    ordering["Ordering"]
    payment["Payment"]
    reporting["Reporting"]

    notification -->|"EVENT_LISTENER"| ordering
    ordering -->|"USES_COMPONENT"| inventory
    ordering -->|"DEFAULT, USES_COMPONENT"| payment
~~~

Read arrows from **source to target**: `ordering` needs APIs/types from `inventory` and `payment`; `notification` has a listener relationship with `ordering`. `reporting` stands alone. This graph does not claim a specific request called both `inventory` and `payment`.

In small diagrams, technical names can serve as Mermaid IDs because they are safe. For uncontrolled data, use generated IDs such as `m0`, `m1` to avoid syntax errors from spaces or special characters. `displayName` should be the **label**, not the key used to connect edges, because display names can collide.

## 6. Auto-Generating Mermaid from JSON with Node.js

For systems with many modules, use a repeatable script that can be re-run after each release. The code below uses **Node.js** and its standard library; no external parser library is required.

Create `modulith-to-mermaid.cjs` in your **practice project**:

~~~javascript
// Run: node modulith-to-mermaid.cjs modulith.json > module-graph.mmd
const fs = require("node:fs");

if (process.argv.length !== 3) {
  console.error("Usage: node modulith-to-mermaid.cjs modulith.json");
  process.exit(2);
}

const data = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
if (!data || typeof data !== "object" || Array.isArray(data)) {
  throw new Error("JSON root must be an object containing application modules");
}

const names = Object.keys(data).sort();
if (names.length === 0) {
  throw new Error("No modules found in JSON");
}

// Avoid using technical names directly in Mermaid syntax.
const ids = new Map(names.map((name, index) => [name, "m" + index]));
const allowedTypes = new Set([
  "DEFAULT", "USES_COMPONENT", "EVENT_LISTENER"
]);

function safeLabel(value) {
  // Keep Unicode letters and simple characters; strip Mermaid metacharacters.
  return String(value)
    .replace(/[^\p{L}\p{N}\p{M} ._()-]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const lines = ["flowchart LR"];

// Declare every node, including standalone modules.
for (const name of names) {
  const module = data[name];
  if (!module || typeof module !== "object" || Array.isArray(module)) {
    throw new Error("Invalid module: " + name);
  }
  if (!Array.isArray(module.dependencies)) {
    throw new Error("Missing dependencies array for " + name);
  }

  const label = safeLabel(module.displayName || name) || "Module";
  lines.push('  ' + ids.get(name) + '["' + label + '"]');
}

// Generate edges from current module to target module.
for (const source of names) {
  const byTarget = new Map();
  for (const dep of data[source].dependencies) {
    if (!dep || typeof dep.target !== "string") {
      throw new Error("Invalid dependency in " + source);
    }
    if (!ids.has(dep.target)) {
      throw new Error("Target does not exist: " + source + " -> " + dep.target);
    }
    if (!Array.isArray(dep.types) || dep.types.length === 0) {
      throw new Error("Missing types: " + source + " -> " + dep.target);
    }

    if (!byTarget.has(dep.target)) {
      byTarget.set(dep.target, new Set());
    }
    for (const type of dep.types) {
      if (!allowedTypes.has(type)) {
        throw new Error("Unsupported dependency type: " + type);
      }
      byTarget.get(dep.target).add(type);
    }
  }

  for (const target of [...byTarget.keys()].sort()) {
    const types = [...byTarget.get(target)].sort().join(", ");
    lines.push(
      "  " + ids.get(source) + " -->|" + types + "| " + ids.get(target)
    );
  }
}

console.log(lines.join("\n"));
~~~

Notable points in the source code above:

- **Validate root and modules:** if the JSON does not match the expected schema, fail with an error message. Do not turn an error page into a diagram.
- **Do not drop isolated modules:** create all nodes in the first loop, then create edges afterward.
- **Preserve dependency direction:** each edge is written from `source`'s ID to `dep.target`'s ID.
- **Verify `target`:** if the JSON references a nonexistent module, raise an error so the user inspects the snapshot instead of drawing an unbacked node.
- **Merge `types` labels:** one source/target pair gets one edge; different relationship types are collected into a set and sorted.
- **Stable IDs:** sort technical names so output diffs stay relatively readable. Do not use display labels as keys.
- **Protect label syntax:** `safeLabel` strips certain Mermaid control characters. If special punctuation must be preserved, extend escaping for your Mermaid version; never mutate internal keys while sanitizing labels.

Run the command:

~~~bash
node modulith-to-mermaid.cjs modulith.json > module-graph.mmd
~~~

With the JSON from section 4, `module-graph.mmd` will contain:

~~~mermaid
flowchart LR
  m0["Inventory"]
  m1["Notification"]
  m2["Ordering"]
  m3["Payment"]
  m4["Reporting"]
  m1 -->|EVENT_LISTENER| m2
  m2 -->|USES_COMPONENT| m0
  m2 -->|DEFAULT, USES_COMPONENT| m3
~~~

The node ordering and IDs generated by the script do not affect semantics. The result is still **5 nodes, 3 directed edge pairs, and 4 relationship type labels** (one edge carrying two types).

## 7. Rendering the Graph for Documentation

You can embed Mermaid code blocks directly in Markdown flavors that support Mermaid. If you need an SVG image to include with documentation, use the Mermaid CLI in an environment with Node.js and permission to install tools:

~~~bash
npx --yes @mermaid-js/mermaid-cli -i module-graph.mmd -o module-graph.svg
~~~

If the CLI is already installed and `mmdc` is available, run `mmdc -i module-graph.mmd -o module-graph.svg`. In CI pipelines, pin the Mermaid CLI version because newer renderers may arrange nodes differently even when data is unchanged.

When diagrams contain sensitive packages and internal relationships, prefer rendering locally or in CI; avoid uploading production JSON to online tools not approved by your organization.

Besides Mermaid, the same graph can be expressed in Graphviz DOT:

~~~dot
digraph Modules {
    rankdir=LR;
    inventory [label="Inventory"];
    notification [label="Notification"];
    ordering [label="Ordering"];
    payment [label="Payment"];
    reporting [label="Reporting"];

    notification -> ordering [label="EVENT_LISTENER"];
    ordering -> inventory [label="USES_COMPONENT"];
    ordering -> payment [label="DEFAULT, USES_COMPONENT"];
}
~~~

Graphviz works well if your environment already has `dot` or needs fine-grained layout control. Regardless of format, the **node/edge set must remain consistent with the JSON**.

## 8. Nested Modules and Multi-Level Diagrams

Some applications use *nested application modules*. The Spring Modulith schema may include `parent` or `nested` fields to represent parent/child module relationships.

When representing hierarchy in Mermaid, you can use `subgraph`:

~~~mermaid
flowchart LR
    subgraph commerce["Commerce"]
        ordering["Ordering"]
        checkout["Checkout"]
    end
    payment["Payment"]
    checkout -->|"USES_COMPONENT"| payment
~~~

In this example, `Commerce` is a visual grouping. **Containment is not a dependency.** Do not automatically generate edges `commerce → checkout` or `ordering → checkout` simply because modules are nested inside a group. To build subgraphs automatically, inspect the actual structure of `parent` and `nested` in your Spring Modulith version.

The script in section 6 intentionally builds a **flat dependency graph**. Not grouping by `parent` does not lose dependency edges, though if a nested structure exists the diagram will not yet show hierarchy information. When extending the script, keep two layers of information separate: **containment** and **dependency**.

For systems with dozens of modules, a global graph can become hard to read. You can create subgraphs focused on key modules or filter edges by `types`. If applying a filter, document the filter clearly so readers do not mistake the filtered diagram for the entire architecture.

## 9. Verifying Results and Comparing Across Deployments

A Mermaid file that renders cleanly can still be semantically wrong. Check:

| What to verify | How to check |
| --- | --- |
| **Node count** | Equals the number of top-level module keys in JSON, including modules with no edges. |
| **Directed edges** | For every `source.dependencies[].target`, there must be `source → target`. |
| **Dependency types** | Keep every element in `types[]`, not just the first element. |
| **Target identifiers** | Every `target` must point to an exposed module. |
| **Hierarchy relationships** | If rendering `parent`/`nested`, do not turn them into fake dependencies. |
| **Duplicate pairs** | Multiple relationship types may be combined onto one edge if all labels are preserved. |
| **Output ordering** | Maintain deterministic ordering for clean diffs. |

For the sample JSON, the verification answer is **5 nodes and 3 edges**. If only 4 nodes appear, the script likely dropped `reporting`. If the `notification → ordering` edge is reversed, the script confused event flow with dependency.

To compare releases, save valid endpoint snapshots per version and generate `module-graph.mmd` for each snapshot. Comparing **module name sets, source/target edge sets, and relationship types** is more reliable than pixel-comparing SVG images; renderers may rearrange layouts even when the architecture is unchanged.

When a graph reveals an unwanted relationship, inspect the source code and use `ApplicationModules.verify()` in tests/CI to check for dependency cycles, internal access violations, or declared dependency restrictions. The Actuator map helps **observe structure**, but does not replace **architectural rule verification**.

## 10. Common Troubleshooting Issues

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `/actuator/modulith` returns 404 | Missing Spring Modulith Actuator, endpoint not exposed, wrong port/base path, or access disabled. | Check dependencies, exposure/access configuration, and actual URL path. |
| Returns 401/403 | Endpoint requires authentication or authorization. | Supply valid credentials; do not disable security just to fetch JSON. |
| Parser fails to read JSON | File contains an HTML login page or error message. | Check HTTP status and response body before running the script. |
| Script reports `target` does not exist | Inconsistent JSON, manual edits, or unexpected schema. | Match `dependencies[].target` against top-level module keys. |
| Module with `dependencies: []` is missing | Nodes drawn only while iterating edges. | Build the full node list separately before generating edges. |
| Arrow points the wrong way | Confused dependency with event flow. | Draw current module → `target`, even for `EVENT_LISTENER`. |
| Missing relationship type on an edge | Read only `types[0]`. | Iterate and combine the entire `types[]` array. |
| Mermaid renderer errors | ID or label contains special characters or invalid syntax. | Generate safe IDs, verify label escaping, and check renderer version syntax. |
| Diagram differs from `Documenter` output | Different format, filter, detection configuration, or running version. | Compare dependency sets under identical conditions, not just visuals. |
| No calls found in traces despite graph edge | Static graph does not mean requests actually traverse the edge; sampling or context propagation also affects traces. | Check execution path, instrumentation, tracing backend, and context propagation setup. |

## 11. Relationship with `Documenter`, Metrics, and Traces

Spring Modulith includes **`Documenter`** to generate C4/UML diagrams and Module Canvases from the `ApplicationModules` model in source/tests. That is usually the right choice when generating architectural documentation from source code. Converting the JSON endpoint to Mermaid focuses on **the structure exposed by the running application build**, making it useful for deployment checks, environment snapshots, and internal tooling.

| Source | Question answered |
| --- | --- |
| `ApplicationModules` / `Documenter` | How does source code partition modules and relationships? What architectural docs are needed? |
| `/actuator/modulith` | Which modules and dependencies does the currently running build recognize? |
| `ApplicationModules.verify()` | Do relationships obey verified architectural rules? |
| Event metrics | How frequently are instrumented events published? |
| Traces with context propagation | Which hops did an observed request or processing flow traverse? |

An `ordering → inventory` edge does not by itself prove every order request calls inventory. To analyze a specific request, use traces/logs; to observe trends, use metrics; to catch invalid dependencies, use architecture tests.

## 12. Exercises and Self-Check Questions

**Exercise 1.** From the JSON in section 4, draw a diagram by hand and confirm there are 5 nodes and 3 edges. Explain why `reporting` must still appear.

**Exercise 2.** Add an `audit` module with `dependencies: []`. Re-run the script: a new node must appear with no new edges.

**Exercise 3.** Change `ordering.dependencies[0].target` to `stock` without adding a `stock` module. The script should raise an error rather than drawing a node without metadata.

**Exercise 4.** Add another dependency entry from `ordering` to `payment` with `types: ["EVENT_LISTENER"]`. The script should merge the relationship types onto a single `ordering → payment` edge without reversing direction.

**Exercise 5.** Capture two snapshots from two authorized deployments. List new/changed nodes and dependencies, then verify whether they were expected changes or require investigation.

**Question 1:** Why use module keys instead of `displayName` to connect edges? Because `displayName` can collide or contain characters unsuitable for IDs; technical keys are referenced directly by `target`.

**Question 2:** Why not use `EVENT_LISTENER` to infer business event direction? Because this type describes a source-code dependency introduced by a listener, not runtime data or full publication flow.

**Question 3:** Can you tell which module is failing based solely on the module graph? No. You also need health checks, logs, metrics, or traces depending on the incident.

**Question 4:** Why does generating a diagram from the endpoint not replace `ApplicationModules.verify()`? Because the diagram only presents relationships; `verify()` executes checks against architectural rules.

## 13. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `modulith` endpoint, JSON schema, and dependency types.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating C4/UML diagrams and Module Canvases with `Documenter`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and boundary checks.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing endpoints.
- [Mermaid — Flowcharts](https://mermaid.js.org/syntax/flowchart.html): node, edge, and `subgraph` syntax.
- [Mermaid CLI](https://github.com/mermaid-js/mermaid-cli): rendering Mermaid into SVG/PNG.

**Remember:** when drawing a module graph from `/actuator/modulith`, preserve **all modules**, **correct dependency directions**, and **all relationship types**. Use safe IDs to produce stable diagrams, treat `parent`/`nested` as hierarchy rather than dependencies, and combine with architecture tests plus metrics/traces when evaluating the system in production.
