# Documenting the meaning of module identifier and display name

## 1. Goal of operational documentation

In a Spring Boot application using **Spring Modulith**, the package structure is analyzed into application modules. When generating architecture documentation, exposing Actuator, or observing module invocations at runtime, each module must be identified consistently.

Spring Modulith provides two concepts with distinct purposes:

- **Module identifier** is the technical name used to identify a module in the architectural model and in inter-module references.
- **Display name** is the human-readable name shown in documentation, diagrams, and observability UIs.

For example, a module may have the identifier **order-processing** and the display name **Quản lý đơn hàng**. The identifier is suitable for configuration, dependency references, metric labels, and operational queries. The display name helps readers understand what role the module performs.

Operational documentation should record both, along with the base package, owner, and key integration points. When a dashboard shows an error in **order-processing**, the on-call engineer can look up the exact module; when a diagram displays **Quản lý đơn hàng**, readers still understand its business role.

## 2. What is a module identifier?

**ApplicationModuleIdentifier** is the type representing the logical identifier of an application module. In the Spring Modulith model, the identifier is derived from the module name according to package detection rules or customized via the **id** attribute of **@ApplicationModule**.

Example package structure:

```text
com.acme.shop
├── ShopApplication.java
├── ordering
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepositoryAdapter.java
├── inventory
│   └── InventoryManagement.java
└── notification
    └── OrderNotificationListener.java
```

With a flat module structure, direct sub-packages under the application package are typically recognized as application modules. In this example, the default logical identifiers are **ordering**, **inventory**, and **notification**.

If a module resides in a multi-level sub-package or the application uses a different naming strategy configuration, the identifier may reflect the relative path under the base package. When **useFullyQualifiedModuleNames** is enabled on **@Modulithic**, how modules are named in references also changes according to that setting.

**The identifier is a technical key.** Do not use accented display names, long descriptive sentences, or language-dependent names as identifiers. Choose a short, stable string that is consistent across module references.

### 2.1. Declaring an explicit identifier

Since Spring Modulith 1.3, **@ApplicationModule** supports the **id** attribute. Metadata can be declared in **package-info.java**:

```java
@org.springframework.modulith.ApplicationModule(
    id = "order-processing"
)
package com.acme.shop.ordering;
```

When using Kotlin or when you prefer not to create `package-info.java`, the annotation can be placed on a type in the module's root package:

```kotlin
package com.acme.shop.ordering

import org.springframework.modulith.ApplicationModule

@ApplicationModule(id = "order-processing")
class ModuleMetadata
```

If **id** is not declared, Spring Modulith derives the logical identifier from the package using the module naming strategy. If **id** is declared, that value is used as the module's identifier.

### 2.2. Identifier naming rules

The **@ApplicationModule.id** API specifies that an identifier must not contain the string **::**. This is the separator Spring Modulith uses in certain references to named interfaces. **ApplicationModuleIdentifier.of(...)** also rejects null, empty values, or values containing **::**.

Operational recommendations:

- Use lowercase letters and hyphens or short names following project conventions.
- Keep the identifier unique within the scope of the module model.
- Avoid embedding version numbers, deployment environments, or temporary team names in the identifier.
- Avoid changing the identifier solely to change capitalization or display formatting.
- If packages might be refactored, consider declaring an explicit **id** to keep the technical key stable.

| Identifier | Assessment | Reason |
| --- | --- | --- |
| **ordering** | Good | Short, clear, stable |
| **order-processing** | Good | Clearly states the module's responsibility |
| **Order Processing** | Not recommended | Contains spaces and formatting unsuitable for a technical key |
| **đơn-hàng** | Not recommended | Encoding-dependent and hard to use consistently across toolchains |
| **ordering::API** | Invalid for id | **::** is reserved for named interface reference syntax |

## 3. What is a display name?

**displayName** is a human-readable name used for displaying the module and generating documentation. Spring Modulith declares this attribute on **@ApplicationModule**:

```java
@org.springframework.modulith.ApplicationModule(
    id = "order-processing",
    displayName = "Quản lý đơn hàng"
)
package com.acme.shop.ordering;
```

Display names can contain Vietnamese diacritics, spaces, and business phrasing:

| Module identifier | Display name |
| --- | --- |
| **order-processing** | Quản lý đơn hàng |
| **inventory** | Quản lý tồn kho |
| **notification** | Gửi thông báo |

The **displayName** attribute defaults to an empty string in the annotation. The **ApplicationModule** model provides **getDisplayName()** with a non-null, non-empty result; when no custom display name is configured, read the actual value from the model rather than assuming a capitalization rule.

Display names can be adjusted to fit business organization or documentation language. For example, **order-processing** can be displayed as **Quản lý đơn hàng** in Vietnamese documentation and **Order Management** in English documentation. Changing the display name does not necessarily require changing the identifier if the module's identity and responsibility remain the same.

However, the display name can also be exported as the **module.name** tag in metrics. If you change the display name, new time series with the new tag value may appear. Overview dashboards should group by identifier to maintain continuity.

## 4. Distinguishing identifier, display name, and base package

These three fields answer three different questions:

| Attribute | Question answered | Example |
| --- | --- | --- |
| Identifier | By what key does the system refer to this module? | **order-processing** |
| Display name | What should a human reader understand this module to be? | **Quản lý đơn hàng** |
| Base package | From which package does this module's code start? | **com.acme.shop.ordering** |

Do not infer the base package from the display name. Also do not use the display name in place of the identifier when declaring dependencies or filtering metrics.

```mermaid
flowchart TD
    A["ApplicationModule"] --> B["Identifier: order-processing"]
    A --> C["Display name: Quản lý đơn hàng"]
    A --> D["Base package: com.acme.shop.ordering"]
    B --> E["Dependency references, metric grouping, operational keys"]
    C --> F["Architecture docs, diagrams, readable labels"]
    D --> G["Package scanning and source ownership"]
```

## 5. Application-level and module-level metadata

Spring Modulith provides metadata at both the application level and the individual module level. Do not mix these two levels:

- **@Modulithic(systemName = "...")** declares the logical name of the entire application for documentation purposes.
- **@ApplicationModule(id = "...", displayName = "...")** declares the identifier and display name of a single module.

Example:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication
@Modulithic(
    systemName = "Acme Shop",
    useFullyQualifiedModuleNames = false
)
class ShopApplication {
}
```

Here **Acme Shop** is the system name. Individual modules still have their own metadata such as **order-processing** and **Quản lý đơn hàng**. **useFullyQualifiedModuleNames** affects how Spring Modulith derives module names from packages and how dependencies are referenced. If you change this setting, re-verify all published module names and configuration references.

## 6. Where is the identifier used in operations?

### 6.1. Application module model

**ApplicationModule.getIdentifier()** returns the module's **ApplicationModuleIdentifier**. Since Spring Modulith 1.3, the older **getName()** API has been deprecated; new code should use **getIdentifier()**.

Example inspecting the module model:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

for (ApplicationModule module : modules) {
    System.out.printf(
            "identifier=%s displayName=%s basePackage=%s%n",
            module.getIdentifier(),
            module.getDisplayName(),
            module.getBasePackage()
    );
}
```

The snippet above is useful for diagnostics or tests. In production, there is no need to print the entire model on every startup if Actuator or architecture documentation already provides equivalent information.

### 6.2. Actuator endpoint /actuator/modulith

Spring Modulith can expose the application module structure via Actuator. When using **spring-modulith-starter-insight**, the required actuator and observability components are included with the starter. If configuring manually, you need **spring-modulith-actuator** and Spring Boot Actuator.

To expose the endpoint over HTTP:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,modulith
```

After the application starts, check:

```bash
curl -sS http://localhost:8080/actuator/modulith
```

The endpoint represents modules as a JSON object keyed by technical module name. Key fields:

| JSON field | Meaning |
| --- | --- |
| **$.{moduleName}** | Technical name of the module; also the target reference in **dependencies[].target** |
| **$.{moduleName}.displayName** | Human-readable display name |
| **$.{moduleName}.basePackage** | Base package of the module |
| **$.{moduleName}.parent** | Parent module if it is a nested module |
| **$.{moduleName}.nested** | Child modules |
| **$.{moduleName}.dependencies[]** | Outgoing dependencies from the module |
| **$.{moduleName}.dependencies[].target** | Technical name of the target module |
| **$.{moduleName}.dependencies[].types[]** | Relationship types such as **DEFAULT**, **USES_COMPONENT**, or **EVENT_LISTENER** |

Illustrative compact response:

```json
{
  "order-processing": {
    "basePackage": "com.acme.shop.ordering",
    "displayName": "Quản lý đơn hàng",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "inventory": {
    "basePackage": "com.acme.shop.inventory",
    "displayName": "Quản lý tồn kho",
    "dependencies": []
  }
}
```

The JSON above is an example to explain the structure, not a fixed output for every application. The actual endpoint only displays modules detected in the application model.

### 6.3. Observability spans and metrics

When Spring Modulith observability is enabled, module invocation spans use tags such as:

| Tag | Meaning |
| --- | --- |
| **module.identifier** | Technical identifier of the module |
| **module.name** | Module name used for display |
| **module.invocation-type** | Invocation type such as **bean** or **event listener** |
| **module.method** | Invoked method; high-cardinality detail |

Event metrics also include the low-cardinality keys **module.identifier** and **module.name**. Therefore:

- Group dashboards and alerts by **module.identifier**.
- Use **module.name** as a legend or display label if needed.
- Do not group overview metrics by method, order ID, customer ID, or per-request variable data.
- When changing an identifier, review dashboards, alerts, dependency references, and log queries.
- When changing a display name, check legends and time series affected by the **module.name** tag change.

Identifier and display name can appear together in the same observability record. Do not treat them as interchangeable aliases.

## 7. Process for documenting modules for operations teams

For each application module, operational documentation should include at a minimum:

| Documentation field | Content to record |
| --- | --- |
| Identifier | Value of **ApplicationModule.getIdentifier()** |
| Display name | Value of **ApplicationModule.getDisplayName()** |
| Base package | Root package of the module |
| Responsibility | Business domain owned by the module |
| Owner | Team responsible for operations |
| Dependencies | Modules that this module depends on |
| Exposed interfaces | APIs/named interfaces published by the module |
| Events | Events the module publishes or listens to |
| Dashboard | Dashboard link filtered by identifier |
| Runbook | How to handle common errors for the module |

Example inventory table:

| Identifier | Display name | Base package | Owner |
| --- | --- | --- | --- |
| **order-processing** | Quản lý đơn hàng | **com.acme.shop.ordering** | Commerce |
| **inventory** | Quản lý tồn kho | **com.acme.shop.inventory** | Supply |
| **notification** | Gửi thông báo | **com.acme.shop.notification** | Customer Experience |

Owner, dashboard, and runbook are organizational operational metadata; Spring Modulith does not infer this information from **@ApplicationModule**.

### 7.1. Checklist when adding a new module

1. Determine the base package and how the module is detected.
2. Choose a stable identifier; if needed, declare an explicit **id**.
3. Choose a short, clear display name appropriate for the documentation language.
4. Document dependencies and named interfaces explicitly.
5. Verify the JSON from **/actuator/modulith**.
6. Verify spans/metrics carry the expected **module.identifier** and **module.name**.
7. Add the module to the operational catalog, dashboard variables, and runbook.

### 7.2. Checklist when renaming or refactoring packages

Before merging changes:

1. Determine whether the identifier changes.
2. If the identifier changes, update **allowedDependencies**, **sharedModules**, and all references by module name.
3. Check **dependencies[].target** from Actuator.
4. Check metric labels, alert rules, dashboard variables, and log queries.
5. Update module map documentation and owners.
6. Confirm the display name still matches the business scope after refactoring.

Changing a package without declaring an explicit **id** can cause the package-derived identifier to change. If you need to preserve identity across refactors, declare **id** and re-verify the model after moving packages.

## 8. Testing metadata to prevent documentation drift

You should have tests verifying the identifier and display name of critical modules. Example:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleMetadataTests {

    @Test
    void exposesStableIdentifierAndDisplayName() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule ordering = modules
                .getModuleByType(OrderManagement.class)
                .orElseThrow();

        assertThat(ordering.getIdentifier().toString())
                .isEqualTo("order-processing");
        assertThat(ordering.getDisplayName())
                .isEqualTo("Quản lý đơn hàng");
    }
}
```

The test needs to import the exact **OrderManagement** from the ordering module:

```java
import com.acme.shop.ordering.OrderManagement;
```

If packages or module detection change, the test will fail when the identifier or display name no longer matches expectations. This is a small but valuable check because the metadata is used simultaneously across Actuator, docs, and observability.

## 9. Conventions for changing identifiers and display names

| Change | Impact | Action required |
| --- | --- | --- |
| Change display name only | Display name in Actuator/docs/metrics may change | Update docs; check legends and metric series |
| Change explicit identifier | Technical key and module references change | Update dependency declarations, dashboards, alerts, log queries, and runbooks |
| Change package without **id** | Package-derived identifier may change | Compare module model before/after; consider declaring a stable **id** |
| Enable fully qualified module names | Naming convention and dependency reference style change | Check all module references and Actuator output |
| Change **systemName** | Application name in documentation may change | Update system-level docs; do not change module identifiers because of this |

Do not change both identifier and display name at the same time unnecessarily. When both must change, split the changes into verifiable steps so the operations team knows which key changed and which dashboards need updating.

## 10. Common errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Module appears under an unexpected package name | Identifier is being derived from the package hierarchy | Check the module base package and naming strategy; declare **id** if a stable key is needed |
| Incorrect display name | **displayName** not declared or annotation placed on wrong package/type | Check **@ApplicationModule** and **getDisplayName()** value |
| Actuator JSON key differs from display name | JSON key is the technical module name; **displayName** is a separate field | Use the JSON key as the technical key; display the **displayName** field for readers |
| Dependency target mismatch | References use the old name after changing identifier/naming strategy | Update **allowedDependencies**, shared module references, and check Actuator |
| Dashboard creates new series after rename | **module.identifier** or **module.name** label changed | Group by a stable identifier; update legends and account for historical series |
| **getName()** API shows deprecation warning | Code uses pre-1.3 API | Migrate to **getIdentifier()** |
| Declaring an identifier with **::** is rejected | **::** is reserved for named-interface references | Choose an identifier without **::** |
| Actuator lacks **/actuator/modulith** | Missing Modulith actuator/Insight starter or endpoint not exposed | Check dependencies and Actuator exposure |
| Module does not appear in the model | Package is outside base package or not matched by detection strategy | Check **@Modulithic**, additional packages, and detection strategy |
| System name confused with module name | Mixing **@Modulithic.systemName** with **@ApplicationModule.displayName** | Document application-level and module-level metadata separately |

## 11. Post-deployment verification workflow

After deploying a version with module metadata changes:

1. Call **/actuator/modulith** in each environment.
2. Compare technical keys, **displayName**, **basePackage**, and dependency targets against release documentation.
3. Trigger a flow through the module to produce invocation spans/metrics.
4. Check **module.identifier** and **module.name** in telemetry.
5. Confirm dashboards filtering by identifier still return data.
6. If an identifier changed, update alerts, recording rules, and log queries before concluding the rollout.

Relying solely on the display name is not sufficient to verify identity because multiple modules may have similar display names or names may be edited. Use identifier and base package for cross-checking.

## 12. Self-check exercises

**Exercise 1.** A module has package **com.acme.shop.ordering**, identifier **order-processing**, and display name **Quản lý đơn hàng**. Which field should be used as the key in dashboards?

**Hint:** Use **module.identifier** with value **order-processing**; the display name is suitable as a display label.

**Exercise 2.** After changing the display name from **Order Management** to **Quản lý đơn hàng**, do you need to change **id**?

**Hint:** No, if the module's identity and responsibility remain unchanged. Update the documentation and check the **module.name** metric label.

**Exercise 3.** The package is moved from **com.acme.shop.ordering** to **com.acme.shop.sales.ordering**. How do you keep the old identifier?

**Hint:** Declare **@ApplicationModule(id = "order-processing")** and re-check **getIdentifier()** and **/actuator/modulith**.

**Exercise 4.** Why should display names not be used in **allowedDependencies**?

**Hint:** Dependency references target the technical name/identifier of a module. The display name is human-readable metadata and can change.

**Exercise 5.** **/actuator/modulith** has key **inventory** and field **displayName** set to **Quản lý tồn kho**. Is this contradictory?

**Hint:** No. The **inventory** key is the technical module name; **displayName** is the name humans use when reading documentation.

## 13. Summary

When documenting Spring Modulith for operations, always distinguish:

- **Identifier:** technical key to identify the module, reference dependencies, group metrics, and run operational queries.
- **Display name:** human-readable name for diagrams, documentation, and observability UIs.
- **Base package:** code location that Spring Modulith uses to build the module model.
- **System name:** logical name of the whole application declared on **@Modulithic**.

Declare a stable identifier when you need to preserve identity across package refactors, choose a meaningful display name for operators, and verify actual outputs from **ApplicationModules**, **/actuator/modulith**, and telemetry. This approach ensures architecture documentation, dependency references, dashboards, and runbooks share a common vocabulary about modules.

### References

- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): **id**, **displayName** attributes, and identifier constraints.
- [Spring Modulith — ApplicationModule model API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): **getIdentifier()**, **getDisplayName()**, and base package.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module detection, package arrangement, and **@Modulithic**.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): JSON schema of **/actuator/modulith**, module observability tags, and metrics.
- [Spring Modulith — ApplicationModuleIdentifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html): creating identifiers and invalid values.
