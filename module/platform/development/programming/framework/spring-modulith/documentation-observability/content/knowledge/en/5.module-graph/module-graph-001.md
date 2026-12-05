# Module Technical Name and Display Name

In Spring Modulith, an **application module** is the architectural boundary of a part of a Spring Boot application: it groups source code, public APIs, and dependency relationships. When generating a **module graph** to communicate with the development team, we often want boxes on the diagram to carry an easy-to-understand name such as **“Order Management”** instead of a short tool-oriented name like `order`.

Spring Modulith distinguishes two ways of referring to a module:

- **Technical name**: in modern APIs, this should be understood as the **module identifier** — the logical identifier that Spring Modulith uses to identify and reference a module.
- **Display name**: a human-readable name used when describing the module in documentation and which can appear on generated diagrams.

For example, a module located in the Java package `com.example.shop.inventory` can have the identifier `inventory` while its display name is **“Inventory Management”**. Both names describe **the same module**, with different intended uses.

This lesson belongs to the **Module graph** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The goal of this module is to combine documentation of application module boundaries with Actuator, event metrics, tracing, and context propagation to understand the modular architecture while the application is running. Distinguishing between these two kinds of names is the foundational step for reading a module graph and correlating it with runtime traces.

## 1. Technical Name: The Logical Identifier of an Application Module

Spring Modulith detects application modules from the package structure and module detection configuration. In the default organization, direct subpackages underneath the package containing the Spring Boot application class are typically treated as modules.

For example:

```text
src/main/java/
└── com/example/shop/
    ├── ShopApplication.java
    ├── order/
    │   ├── OrderManagement.java
    │   └── internal/
    ├── inventory/
    │   ├── InventoryManagement.java
    │   └── internal/
    └── notification/
        └── NotificationService.java
```

In this default case, identifiers usually correspond to the last segment of the package name:

| Module base package | Default technical name / identifier | Assumed responsibility |
| --- | --- | --- |
| `com.example.shop.order` | `order` | Receiving and processing orders |
| `com.example.shop.inventory` | `inventory` | Managing stock quantities and reservations |
| `com.example.shop.notification` | `notification` | Handling notifications |

An identifier **is not necessarily a Java class name**, bean name, deployment service name, or the entire full package string. How identifiers are created can vary depending on module detection configuration, enabling qualified module names, and custom metadata. Therefore, when exactness matters, inspect the project's actual `ApplicationModules` model rather than guessing from a directory diagram.

Identifiers play an important role when:

1. Describing allowed module dependencies, such as `allowedDependencies`.
2. Looking up modules in the Spring Modulith architectural model.
3. Distinguishing modules when exporting documentation or organizing tests along module boundaries.
4. Linking or correlating with observability records that carry module information, if provided by instrumentation.

**Terminology note:** some documentation or older APIs refer to the identifier as the *logical name* or use the `getName()` method. Since Spring Modulith **1.3**, the `ApplicationModule.getIdentifier()` API returns an `ApplicationModuleIdentifier`; `getName()` is marked deprecated in versions with the new API. When reading examples on the Internet, check the version before copying them.

## 2. Display Name: A Name for Humans Reading Documentation

The display name is a label describing a module for human readers. It should generally be phrased in **business language** so product owners, architects, and developers all understand the module's role.

For example:

| Identifier | Suggested display name | Why is the display name useful? |
| --- | --- | --- |
| `order` | Order Management | Conveys purpose rather than just naming a package |
| `inventory` | Inventory | Short, clear responsibility |
| `payment` | Payment | Fits business flow diagrams |
| `notification` | Customer Notification | Distinguishes from other technical notification types |

Spring Modulith provides the `displayName` attribute on the `@ApplicationModule` annotation to declare a display name. When not declared, `ApplicationModule.getDisplayName()` still returns a name for display according to the framework version's default rules, though that label might not capture business terminology well.

The key point: **changing the display name does not mean changing the identifier, package, or module dependencies**. If the `inventory` module currently displays “Inventory” and you want to change it to “Stock”, that is a change in documentation wording; the logical identifier can remain unchanged.

## 3. Setting the Display Name with `@ApplicationModule`

In Java, the common place to declare module metadata is `package-info.java` at the **module's root package**.

For example, `src/main/java/com/example/shop/inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

And `src/main/java/com/example/shop/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

Under the default module detection configuration, the expected result is:

| Property | `order` module | `inventory` module |
| --- | --- | --- |
| Base package | `com.example.shop.order` | `com.example.shop.inventory` |
| Identifier | `order` | `inventory` |
| Display name | “Order Management” | “Inventory Management” |
| `allowedDependencies` definition in example | `inventory` | No specific restriction declared |

In `allowedDependencies`, we use the **identifier `inventory`**, not the display string **“Inventory Management”**. This is a functional distinction: the reference value must accurately identify the module in the model.

> For example, `allowedDependencies = "inventory"` only expresses that the `order` module is allowed to depend on `inventory` within Spring Modulith's verification scope. It **does not automatically create** Java calls from order to inventory, nor does it **assert** that the current ordering flow already uses inventory.

The annotation can be declared at the type level in certain contexts/versions (especially to support languages that do not use `package-info.java`), but this Java example chooses `package-info.java` so metadata sits directly at the package boundary.

## 4. How Do Technical Names and Display Names Appear on a Module Graph?

A module graph is a diagram representing the application modules along with the dependency relationships detected from the application. In a business-oriented diagram, the **display name** is well-suited as the label on the module box; the **identifier** is suited for exact references in code and architectural verification.

An **illustrative** relationship example:

```mermaid
flowchart LR
    O["Order Management (order)"]
    I["Inventory Management (inventory)"]
    P["Payment (payment)"]
    N["Notification (notification)"]

    O -->|depends on| I
    O -->|depends on| P
    N -->|references API/events| O
```

In the diagram above, the part before the parentheses is the **display name**, and the part inside the parentheses is the **identifier**. This is an illustrative convention to help learners see both kinds of names at once; diagrams generated by Spring Modulith **do not necessarily** display both using this exact parenthesized format.

A module graph reflects **structural dependency relationships** detected by Spring Modulith, not the trace graph of a request. An arrow `order → inventory` indicates a dependency analyzed in the code; it does not prove that the call occurred while handling a specific request.

### Why are display names valuable in auto-generated documentation?

Packages like `order` and `inventory` are easy for developers to understand, but as an architecture grows, technical names such as `billing`, `fulfillment`, or `customerprofile` can appear. Display names help documentation use consistent business terminology:

- `billing` → **Invoicing**
- `fulfillment` → **Order Fulfillment**
- `customerprofile` → **Customer Profile**

As a result, a module graph can be used in design discussions, onboarding, impact assessments, and module boundary reviews without requiring readers to know the detailed Java package structure.

### Do not equate a nice name with a proper boundary

A module named “Payment Processing” can still depend directly on another module's `internal` classes. A display name **does not protect** APIs or hide invalid dependencies. To evaluate boundaries, you must combine `ApplicationModules.verify()`, module verification rules, and proper public API organization.

## 5. Reading Identifiers and Display Names via API

Spring Modulith builds the `ApplicationModules` model from the Spring Boot application class. You can iterate over the modules in a test to see **which names the framework actually recognizes**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleNamesTests {

    @Test
    void printModuleNames() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.forEach(module -> System.out.printf(
                "id=%s | display=%s | package=%s%n",
                module.getIdentifier(),
                module.getDisplayName(),
                module.getBasePackage()
        ));
    }
}
```

`ShopApplication` is the hypothetical `@SpringBootApplication` class name in this example. When applying this to another project, replace it with the actual application class and place the test in a package that can access that class.

With the example modules from section 3, output similar to the following is reasonable:

```text
id=order     | display=Order Management     | package=com.example.shop.order
id=inventory | display=Inventory Management | package=com.example.shop.inventory
```

This is an **illustrative expected result**, not logs captured from a real project. How `JavaPackage` is printed in output can also differ across versions, so do not write tests that depend on this log formatting.

More importantly, tests help detect discrepancies such as:

- A module intended to be named `inventory` gets a different identifier due to detection configuration.
- A module is detected from an unintended package.
- The annotation was placed in the wrong package, so the display name was not applied.
- Two modules have similar-looking labels, causing confusion when exporting documentation.

If the project uses an older version of Spring Modulith that does not yet have `getIdentifier()`, consult the corresponding API for that release line instead of applying the snippet above verbatim.

## 6. Generating a Module Graph to Verify Display Names

Spring Modulith provides `Documenter` in its documentation library. A simple test example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureDocumentationTests {

    @Test
    void generateModuleGraph() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
```

The example requires the **`spring-modulith-docs`** dependency with a version compatible with Spring Boot/Spring Modulith, typically declared in test scope when documentation is only generated in tests. With the default configuration, generated documentation artifacts are usually placed in the `spring-modulith-docs` directory under the build output, such as `target/spring-modulith-docs` with Maven or `build/spring-modulith-docs` with Gradle. Exact API details, paths, and diagram styles can vary by release line.

After running the test, inspect the generated diagram:

1. Are all the expected modules present?
2. Does the label for `order` show “Order Management” as specified in metadata?
3. Do the edges between modules accurately reflect existing dependencies?
4. Are the labels meaningful to business readers, or are they duplicated/confusing?

In Spring Modulith's `Documenter.DiagramOptions` API, there is also `withDefaultDisplayName(Function<ApplicationModule, String>)` to customize how default labels are chosen when building diagrams. This mechanism **belongs to Documenter's presentation layer**; it is not a way to change a module's identifier in the architectural model. Prefer declaring `displayName` directly on the module when the name needs to be consistent across multiple documentation outputs.

### Generated diagrams are not the single source of truth

A diagram is the result of **source code + metadata + detection rules + Documenter options** at the time of generation. A previously generated PNG, SVG, or PlantUML snippet can become stale when packages or module relationships change. Documentation should be regenerated as part of the test/build workflow according to team conventions.

## 7. When Should You Override the Technical Name?

In most applications, identifiers should be kept concise, stable, and reflective of module responsibility. Even though the package name can determine the default identifier, **the identifier does not have to fluctuate every time a technical name in code is refactored**, if the framework version supports specifying it explicitly.

In Spring Modulith versions that support the `id` attribute of `@ApplicationModule`, a custom identifier can be declared:

```java
// com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    id = "stock",
    displayName = "Inventory Management"
)
package com.example.shop.inventory;
```

In that case, `stock` becomes the desired logical identifier for this module. The package remains `com.example.shop.inventory` and the display name remains “Inventory Management”. The `id` declaration **only applies to Spring Modulith release lines that support that attribute**; older versions that only have `displayName` and `allowedDependencies` will fail to compile this snippet.

If the `order` module wants to allow dependencies only on the newly renamed module, the declaration must use the new identifier:

```java
// com/example/shop/order/package-info.java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = "stock"
)
package com.example.shop.order;
```

The differences:

| Concept | Before custom identifier | After setting `id = "stock"` |
| --- | --- | --- |
| Java package | `com.example.shop.inventory` | `com.example.shop.inventory` |
| Identifier | `inventory` | `stock` |
| Display name | “Inventory Management” | “Inventory Management” |
| Reference string in `allowedDependencies` | `inventory` | `stock` |

You should not change an identifier solely to improve diagram appearance. **Display name** already solves that. Changing an identifier can affect places that reference the module by its technical name, such as `allowedDependencies`, related configurations, and tests/documentation outputs that use the identifier.

### Consequences of renaming a package

If the identifier is derived by default from the package, renaming `com.example.shop.inventory` to `com.example.shop.stock` can cause the identifier to change as well. Before refactoring, you should:

1. Check the current module identifier via the API.
2. Find every reference to the identifier, especially `allowedDependencies`.
3. Decide whether the identifier should remain stable or change in sync with the package.
4. Re-run architectural verification and regenerate the module graph.
5. Update any documentation or module mapping tables used in observability systems.

Changing a **display name** usually has a smaller impact, though it can still affect documentation links/snapshots and how operators search for labels on dashboards if the system already uses the display name as display information.

## 8. Good Naming Practices for Module Graphs

A sensible convention keeps the module graph readable and avoids tooling conflicts:

| Criterion | Technical name / identifier | Display name |
| --- | --- | --- |
| Uniqueness | Must distinguish modules within the model scope | Should be distinct enough to avoid confusion on diagrams |
| Stability | Prefer stability as it is used as a reference key | Wording can be refined to serve readers |
| Language | Short, unaccented, easy to use in code/config | Follows the team's business terminology, may be Vietnamese |
| Length | Usually concise like `order`, `payment` | Clear enough like “Order Management”, “Payment Processing” |
| Intended use | Lookup, dependency verification, metadata linking | Documentation, module graphs, architectural explanations |
| Changes | Requires assessing all places using the identifier | Mainly assess impact on documentation and dashboards |

Practical recommendations:

- One identifier corresponds to **one defined functional boundary**; avoid reusing the same name across different modules.
- Display names express the module's **responsibility**; avoid generic labels like “Common” or “Service” if they do not accurately reflect the content.
- Do not write display names as overly long sentences that make nodes on the module graph hard to read.
- If two modules are related but have different roles, give them distinct labels, e.g., “Shipping Fee Calculation” and “Shipment Tracking”.
- Maintain an **identifier ↔ display name ↔ base package mapping table** when architectural documentation is used by multiple teams.

For example, the mapping table below is clearer than a free-form list of names:

| Identifier | Display name | Base package |
| --- | --- | --- |
| `order` | Order Management | `com.example.shop.order` |
| `inventory` | Inventory Management | `com.example.shop.inventory` |
| `payment` | Payment Processing | `com.example.shop.payment` |

## 9. Connecting the Module Graph with Actuator, Metrics, and Tracing

The goal of the documentation/observability module is to use architectural documentation as an **anchor for explaining operational data**. Module names typically appear in three different contexts:

1. **Module graph / documentation:** represents boundaries and dependencies at the source code level.
2. **Model/module information exposed by Spring Modulith:** describes the modules detected by the framework, queryable via API and appropriate Actuator integrations.
3. **Logs, metrics, and traces:** describe execution activity, sometimes tagged with module information if corresponding instrumentation is present.

These are three complementary perspectives. Not every Spring Boot span or metric automatically carries a “module” attribute, and you should not assume tag names or Actuator endpoints are identical across all versions.

### Correlation example

Suppose the module graph describes:

```text
order (Order Management) ──> inventory (Inventory Management)
```

When a `POST /orders` request arrives, an instrumented trace might show a place-order span in `order` followed by a reserve-stock span in `inventory`. To correlate accurately:

- Use the **identifier** to know precisely which module a span/tag or log refers to when observability data contains module information.
- Use the **display name** to present results understandably to dashboard viewers.
- Use **traceId/spanId** to follow a single execution; do not replace them with module names.
- Use **business keys** such as `orderId` to relate asynchronous retry executions when trace context does not propagate continuously.
- Use the **module graph + structural verification** to check whether module dependencies are valid; use **traces, metrics, and logs** to observe actual runtime behavior.

Pay attention when handling asynchronous events: `order` may publish an event for `notification`, while the listener runs at a different time or on a different thread. Depending on how context propagation is configured, the event-handling operation may appear in the same trace, a different trace, or not appear in the trace at all. This **does not change the identifier or display name** of either module.

### Should display names be used as metric tags?

Usually, if you want to attach a module to a metric, consider using a **technical identifier with a small, stable set of values**. Display names may be edited to improve documentation wording; using them as long-term grouping keys can split historical charts when labels change. Whichever approach you choose, verify the actual tags supported by your instrumentation and avoid creating high-cardinality metrics.

## 10. Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| “Technical name and display name are always the same.” | They can be the same by default, but can be separated via module metadata. |
| “Changing `displayName` changes the module referenced by `allowedDependencies`.” | Dependencies use the logical identifier, not the display label. |
| “The package name is always the full identifier.” | The default identifier is usually derived from the package, and may also be affected by detection rules/customization. |
| “Changing the display name fixes invalid module dependencies.” | It only changes the label; you must fix the actual dependency and run architectural verification. |
| “A module graph is a trace tree.” | A module graph represents dependency structure; a trace reflects an instrumented execution. |
| “All versions support `@ApplicationModule(id = ...)`.” | Support for customizing `id` depends on the version; verify against the API in use. |
| “Every span contains the module name for lookup.” | You must check the observability instrumentation and trace export configuration. |
| “Changing `displayName` never has any impact.” | Documentation and dashboards using the label may need updating; whether the impact is minor or major depends on integration. |

## 11. Practice Exercise

Imagine a Spring Boot application with three packages:

```text
com.example.shop.order
com.example.shop.inventory
com.example.shop.notification
```

Proceed in order:

1. **Declare metadata:** add `package-info.java` for `order` and `inventory` with display names “Order Management” and “Inventory Management”, respectively. Keep the default identifiers.
2. **Inspect identifiers:** use `ApplicationModules.of(ShopApplication.class)` and print `getIdentifier()`, `getDisplayName()`, and `getBasePackage()` for each module.
3. **Restrict dependencies:** in the `order` module, try `allowedDependencies = "inventory"` when the actual code is designed for that dependency. Explain why this string uses `inventory` rather than “Inventory Management”.
4. **Generate the diagram:** run a `Documenter` test to create the module graph. Inspect the labels on the diagram and match the edges against existing code.
5. **Change the display name:** change “Inventory Management” to “Warehouse”, regenerate the documentation, and compare. Does the identifier change?
6. **Try a controlled identifier change:** if the project version supports the `id` attribute, set `id = "stock"` for the inventory module and update references accordingly. Use the API and verification to confirm the new logical name.
7. **Correlate at runtime:** if Actuator/tracing is configured, execute an order placement flow and check whether traces/logs provide module information. Explain why checking the module graph is still necessary.

**Expected outcomes:** build a mapping table between package, identifier, and display name; know how to adjust documentation labels without altering logical references; know when changing an identifier requires updating dependent references; and distinguish the value of a module graph from runtime observability data.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): how application modules are detected, declaring `@ApplicationModule`, and `allowedDependencies`.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): using `ApplicationModules` and `Documenter` to generate diagrams and the Module Canvas.
- [`ApplicationModule` annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): `displayName`, `id`, and `allowedDependencies` attributes in the current API.
- [`ApplicationModule` core API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): `getIdentifier()`, `getDisplayName()`, and `getBasePackage()`.
- [`Documenter.DiagramOptions` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.DiagramOptions.html): presentation options for names on diagrams.

The `current` API URLs change with the current release. When applying these examples to a real project, choose the documentation matching the **Spring Modulith version locked in dependency management**, especially for `id` and newer API methods.
