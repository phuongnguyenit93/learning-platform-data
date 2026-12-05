# JSON Format of Module Actuator in Spring Modulith

## 1. What Is Module Actuator JSON Used For?

Spring Modulith helps organize a Spring Boot application into **application modules** with clear API boundaries and dependency relationships. At runtime, **Application Module Actuator** provides the module model via the HTTP endpoint `GET /actuator/modulith`. As a result, operational or documentation tools can read the exact module structure recognized by Spring Modulith from the source code.

For example, an e-commerce system has three modules:

- `ordering`: receives and processes orders.
- `inventory`: manages stock.
- `notification`: listens to order events to send notifications.

The JSON from Module Actuator helps answer: which modules does the system recognize, where do their root packages reside, and which module **depends on** which module. This is a **structural representation**, not a log of individual calls or runtime latency measurements.

> **Goal:** read the JSON response structure, distinguish dependency directions and types, query data with common tools, and know when to combine the module graph with metrics/tracing to verify architecture.

## 2. Distinguishing Two Common JSON Responses

### 2.1. `GET /actuator`: Endpoint Discovery Document

When Spring Boot Actuator is enabled and the `modulith` endpoint is exposed, a response from `GET /actuator` may contain the following snippet (abbreviated):

```json
{
  "_links": {
    "self": {
      "href": "http://localhost:8080/actuator",
      "templated": false
    },
    "modulith": {
      "href": "http://localhost:8080/actuator/modulith",
      "templated": false
    }
  }
}
```

This is Actuator's **discovery document**: `_links.modulith.href` indicates the URL to access the endpoint. It is **not module graph data**. Other links such as `health` and `metrics` can coexist; the actual URL varies with management port, base path, proxy, or security configuration.

### 2.2. `GET /actuator/modulith`: Module Structure JSON

The primary response of Module Actuator is a **JSON object**. Each **top-level key** is the technical name of an application module. The value at that key is an object containing the module's metadata and dependencies.

```text
{
  "<module-identifier>": {
    "displayName": "...",
    "basePackage": "...",
    "dependencies": [
      {
        "target": "<another-module-identifier>",
        "types": ["DEFAULT" | "USES_COMPONENT" | "EVENT_LISTENER"]
      }
    ],
    "parent": "...",  // may be absent
    "nested": ["..."]  // may be absent
  },
  "<another-module-identifier>": { ... }
}
```

The block above **illustrates the schema**, not valid JSON to copy into a program: comments `//`, ellipses `...`, and `|` notation are just annotations. See the valid JSON example immediately below to test with a parser.

**Key takeaway:** the response does not wrap modules in `modules: []`, `items: []`, or `data: {}`. Any JSON reader must iterate over **dynamic keys at the root**, instead of looking for a nonexistent `modules` array.

## 3. Valid JSON Example and How to Read It

Suppose `ordering` uses a Spring bean from the `inventory` API, while `notification` listens to the `OrderPlaced` domain event published by `ordering`. An **illustrative, directly parseable** response:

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

Reading the JSON from **outside in**:

1. Keys `inventory`, `ordering`, `notification` are **module identifiers** used to reference each other.
2. `ordering.basePackage` is the root package of the ordering module: `com.example.shop.ordering`.
3. `ordering.displayName` is a human-readable name used in UI/docs; it is not necessarily identical to the `ordering` key.
4. `ordering.dependencies[0].target = "inventory"` means **ordering depends on inventory**. The dependency direction goes **from the module containing the `dependencies` array to the module named in `target`**.
5. `ordering.dependencies[0].types = ["USES_COMPONENT"]` describes the dependency type as using a Spring component.
6. `notification.dependencies[0].target = "ordering"` shows that notification has a dependency on ordering because it listens to an event defined/published by ordering.
7. `inventory.dependencies = []` means **no outgoing dependencies were detected here**, not that no module calls inventory.

Corresponding dependency direction diagram:

```mermaid
flowchart LR
    O["ordering"] -->|"USES_COMPONENT"| I["inventory"]
    N["notification"] -->|"EVENT_LISTENER"| O
```

Note: this diagram is a **module dependency graph**, not the order in which a request travels from HTTP to the database. To follow a specific request's path, you need tracing and appropriate spans.

## 4. Explaining Each JSON Field with JSONPath

According to the official Spring Modulith documentation, the following paths describe the response structure:

| JSONPath / Field | Data Type | Meaning |
| --- | --- | --- |
| `$.{moduleName}` | Object | Module corresponding to **technical name** `moduleName`; this key is also the target of `dependencies[].target` |
| `$.{moduleName}.displayName` | String | Human-friendly display name |
| `$.{moduleName}.basePackage` | String | Full name of the base package defining the module |
| `$.{moduleName}.dependencies` | Array | List of relationships **outgoing** from this module |
| `$.{moduleName}.dependencies[*].target` | String | Technical key of the target module, e.g., `inventory` |
| `$.{moduleName}.dependencies[*].types` | Array of strings | One or more dependency types to the same target |
| `$.{moduleName}.parent` | String, optional | Parent module identifier if this is a nested module |
| `$.{moduleName}.nested` | List of names, optional | Nested child modules of the current module, if any |

In this table, `{moduleName}` is a **placeholder variable**, not a literal field name in the JSON. Real path examples:

- `$.ordering.displayName` → `"Ordering"`.
- `$.ordering.basePackage` → `"com.example.shop.ordering"`.
- `$.ordering.dependencies[0].target` → `"inventory"`.
- `$.notification.dependencies[0].types[0]` → `"EVENT_LISTENER"`.

### 4.1. Why Is `dependencies` an Array?

A module can depend on multiple modules, so `dependencies` is an array of **edges**. Each edge specifies a `target` and a set of `types`. For example, a `checkout` module both uses a bean from and listens to an event of the `payment` module:

```json
{
  "checkout": {
    "basePackage": "com.example.shop.checkout",
    "displayName": "Checkout",
    "dependencies": [
      {
        "target": "payment",
        "types": ["USES_COMPONENT", "EVENT_LISTENER"]
      }
    ]
  },
  "payment": {
    "basePackage": "com.example.shop.payment",
    "displayName": "Payment",
    "dependencies": []
  }
}
```

Here **one target** has **multiple relationship types**. Do not write a parser that only takes `types[0]` and assumes it has read everything. The order of elements in `types` carries no call-order semantics; treat it as a set of dependency labels.

### 4.2. What Do the Three `types` Values Mean?

| Value | Structural Meaning | Example |
| --- | --- | --- |
| `DEFAULT` | Regular Java type dependency; this module references a type from another module | A DTO or interface from another module is used in code |
| `USES_COMPONENT` | Dependency involving a Spring bean/component from another module | Bean `OrderService` calls bean `InventoryManagement` |
| `EVENT_LISTENER` | Relationship detected via listening to an application/domain event | `notification` listens to `OrderPlaced` declared by `ordering` |

`EVENT_LISTENER` does not mean "the event listener succeeded at runtime"; it is a **dependency type in the module structure**. Similarly, `USES_COMPONENT` does not tell how many times a bean is called or how fast the call is.

### 4.3. `parent` and `nested`: Two Optional Fields

With nested modules, Spring Modulith currently supports representing the parent module and the list of child modules. In a model with module `inventory` and nested module `inventory.reservation`:

- The nested module object may carry `parent` pointing to the parent module.
- The parent module object may carry `nested` containing the names of nested modules.
- These fields are **not required** to appear in every module or every Spring Modulith version; their absence does not mean the JSON is malformed.

A nested application module is a Spring Modulith architectural concept, **distinct** from an ordinary Java subpackage. Do not automatically assume every `internal` folder or every subpackage is a nested module.

## 5. Enabling the Endpoint and Fetching JSON in Spring Boot

### 5.1. Required Dependencies

If the project already uses `spring-modulith-starter-insight`, it may already include support for Module Actuator. If you only need the module model endpoint, use Spring Modulith Actuator together with Spring Boot Actuator according to your project's dependency management.

Example with Gradle Kotlin DSL:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-actuator")
    runtimeOnly("org.springframework.boot:spring-boot-starter-actuator")
}
```

Or Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-actuator</artifactId>
    <scope>runtime</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
    <scope>runtime</scope>
</dependency>
```

These snippets assume the project already manages compatible Spring Boot and Spring Modulith versions; if not, configure the corresponding BOM/versions. You do not need to declare both `spring-modulith-starter-insight` and `spring-modulith-actuator` just to enable the same feature.

### 5.2. Exposing the Endpoint over HTTP

`modulith` is the endpoint ID, while Spring Boot Actuator's default URL typically has the `/actuator` prefix. Example configuration for a learning environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, modulith
```

Test:

```bash
curl -i http://localhost:8080/actuator
curl -sS http://localhost:8080/actuator/modulith
```

The second response is expected to be a JSON object whose keys correspond to application modules. If using `management.server.port`, `management.endpoints.web.base-path`, or a reverse proxy, adjust the URL accordingly. Endpoint access permission and HTTP exposure are two separate layers of conditions: the endpoint must be on the classpath, allowed to operate, exposed, and the request must pass security.

**Security note:** the JSON exposes base packages and internal dependencies; restrict endpoint access to the management zone / operations team. Exposing `modulith` does not mean opening all Actuator endpoints.

## 6. Querying the JSON to Answer Architectural Questions

### 6.1. With `jq` in the Terminal

Suppose the endpoint returns JSON matching the structure in Section 3. On a system with `jq`:

**List module identifiers:**

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'keys[]'
```

Illustrative output:

```text
inventory
notification
ordering
```

**Read the package of a module:**

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r '.ordering.basePackage'
```

Output: `com.example.shop.ordering`.

**Export the list of dependency edges and relationship types:**

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] as $m | $m.value.dependencies[]? |
      "\($m.key) -> \(.target) [\(.types | join(", "))]"'
```

Illustrative output:

```text
notification -> ordering [EVENT_LISTENER]
ordering -> inventory [USES_COMPONENT]
```

The `[]?` expression safely skips empty or missing dependency arrays. The command output depends on actual modules and JSON traversal order; module names are not inferred by `jq` from package names.

### 6.2. With Jackson in Java

If you want to generate a module graph report, you can parse the JSON into a `JsonNode` tree and iterate over dynamic keys. Suppose the `json` variable holds the **response body** of `GET /actuator/modulith`:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Iterator;
import java.util.Map;

public class ModulithDependencyReader {

    public static void printDependencies(String json) throws Exception {
        JsonNode root = new ObjectMapper().readTree(json);

        if (!root.isObject()) {
            throw new IllegalArgumentException("Expected module map JSON");
        }

        Iterator<Map.Entry<String, JsonNode>> modules = root.fields();
        while (modules.hasNext()) {
            var module = modules.next();
            String source = module.getKey();

            for (JsonNode dependency : module.getValue().path("dependencies")) {
                String target = dependency.path("target").asText();
                String types = dependency.path("types").toString();
                System.out.printf("%s -> %s %s%n", source, target, types);
            }
        }
    }
}
```

The advantage is not having to assume a fixed list of modules. When a program needs to compute module depth or build a graph, it can collect `(source, target, types)` edges and construct its own model. For multi-version compatibility, parsers should accept optional fields and not rely on object key ordering.

### 6.3. Reading Incoming Dependencies

In Section 3's example, `inventory.dependencies = []`, yet the `inventory` module **still has an incoming dependency** from `ordering`. To find out "which modules depend on inventory," you must iterate over **all modules** and search for edges with `target == "inventory"`. You cannot obtain incoming dependencies directly by reading `inventory.dependencies`.

An illustrative `jq` query:

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] as $m | $m.value.dependencies[]? |
      select(.target == "inventory") | $m.key'
```

Output: `ordering`. This is a **reverse-direction** lookup compared to reading `dependencies` directly.

## 7. What the JSON Does **Not** Provide

Module Actuator JSON describes the architectural model recognized by the framework. It **does not record a runtime interaction history**:

| Question | Answered by `/actuator/modulith` JSON? | Appropriate Tool / Evidence |
| --- | --- | --- |
| "Which modules does the application have?" | **Yes** | Root keys in JSON |
| "How does ordering depend on inventory?" | **Yes** | `ordering.dependencies[].target/types` |
| "What is inventory's root package?" | **Yes** | `inventory.basePackage` |
| "Which methods did the last HTTP request actually traverse?" | **No** | Traces/spans when instrumented |
| "How long did calls to inventory take, and how many failed?" | **No** | Timers, Counters, and tracing backend |
| "Did the OrderPlaced domain event arrive and finish in the listener?" | **No** | Event publication registry, logs, and related metrics/traces |
| "Do all dependencies obey published boundaries?" | **Does not prove by itself** | `ApplicationModules.verify()` and architecture tests |

In a Spring Modulith system with **Insight**, **Module Actuator** and **observability** complement each other. The endpoint provides the **detected module graph**; module spans and traces reveal **instrumented interactions** at runtime; event metrics report **publication counts**. Do not use one of these sources to infer the results of another without verification.

## 8. Practice Loop: Checking That JSON Matches the Design

Assuming three modules `ordering`, `inventory`, `notification`:

1. **Confirm the endpoint is exposed.** Call `GET /actuator`, check `_links.modulith.href`; if the link is missing, verify dependencies, exposure, and access permissions.
2. **Fetch the module response.** Call `GET /actuator/modulith`; verify the root is an object, not a `modules` array.
3. **Cross-check module identifiers.** Ensure keys `ordering`, `inventory`, and `notification` exist with the right `basePackage`.
4. **Cross-check edge directions.** Check `ordering -> inventory` with `USES_COMPONENT`; if notification listens to an event from ordering, you may see `notification -> ordering` with `EVENT_LISTENER`.
5. **Test structural changes.** Add or remove a source dependency in a test environment, rebuild/restart the application, and compare the JSON. Do not expect JSON to change mid-run just because a different request hits the application.
6. **Verify architectural rules independently.** Run tests using `ApplicationModules.verify()` to catch boundary violations; use traces/metrics when investigating actual calls.

### 8.1. When Results Differ from Expectations

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `GET /actuator/modulith` returns 404 | Missing dependency, not exposed, endpoint unavailable, or different URL/port | Check Actuator discovery, runtime classpath, management config |
| Returns 401/403 | Security blocking the endpoint | Check Spring Security and permissions of the operations account |
| Unexpected module keys | Package structure or custom module detection differs from design | Check `@SpringBootApplication` root package, `@ApplicationModule`, detection strategy |
| Dependency appears "reversed" | Misread `target` as the module calling into the current module | Read from owner of `dependencies[]` to `target` |
| Multiple `types` on one dependency | A pair of modules has multiple dependency kinds | Iterate over the entire `types` array |
| `parent` or `nested` missing | Not using nested modules or version/schema does not emit the fields | Check nested module config and framework version in use |
| JSON shows dependency but trace does not | Dependency describes structure, does not guarantee the request ran or was traced | Send a request through the instrumented entry point; check sampling/exporter |

## 9. Version Differences and Notes When Building Tools

- Current Spring Modulith documentation names the endpoint **`modulith`**; very old versions used the ID **`applicationmodules`**. When maintaining older projects, check the documentation for the exact version in use.
- Newer versions add `parent` and `nested` for nested modules. Custom tools should treat these as optional fields and avoid hardcoding an inextensible schema.
- If you need to export metadata as JSON during build/test, Spring Modulith also provides `ApplicationModulesExporter`. The `toJson()` and `toFullJson()` APIs serve different needs; the detailed output of `toFullJson()` should not be assumed to be the standard schema of `/actuator/modulith`.
- **JSON object key order carries no business meaning**. Do not infer module startup order, event ordering, or method call chains from key order in the response.
- When saving JSON snapshots to compare across versions, normalize key order and strip serialization-only differences; simultaneously track dependency types, module identifiers, and base packages to identify real changes.

## 10. Summary

To read Module Actuator JSON accurately, remember four rules:

1. `GET /actuator` gives the **endpoint link**; `GET /actuator/modulith` returns the **module map**.
2. Each **root key** is a **module identifier**; metadata includes `displayName`, `basePackage`, and the `dependencies` array.
3. Dependencies point **current module → `target`**; `types` may contain multiple values from `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`.
4. The JSON reflects **application module structure**. To measure runtime interactions, combine tracing, metrics, and module boundary tests.

By reading this structure accurately, development teams can generate module graphs, build dependency reports, detect changes across deployments, and reconcile runtime data with the expected architecture.

### References

- [Spring Modulith — Production-ready Features, Application Module Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html): JSONPath definitions, `dependencies` semantics, and response examples.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): defining application modules, module APIs, and nested modules.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure rules and access restrictions.
- [Spring Modulith — ApplicationModulesExporter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/util/ApplicationModulesExporter.html): distinguishing API JSON export from the runtime endpoint.
