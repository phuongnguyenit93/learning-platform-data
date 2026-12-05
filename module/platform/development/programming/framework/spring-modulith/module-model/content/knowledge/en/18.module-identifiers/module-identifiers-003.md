# How Do Display Name and Identifier Differ?

In Spring Modulith, each application module has an identifier so other modules can reference it. A module can also have a reader-friendly display name in architectural documentation. These two values serve two different purposes: the **identifier** is used to identify the module in the model and dependency declarations; the **display name** is used to present the module to human readers.

For example, a module with the package **com.acme.shop.inventory** can use the identifier **inventory** and the display name **Inventory Management**. When the display name is changed to **Stock Management**, the dependency of the **order** module still references **inventory**. Conversely, if the identifier is changed to **stock**, dependency declarations using the old identifier must be reviewed and updated.

In SPRING_MODULITH_MODULE_MODEL, clearly distinguishing these two values helps keep the dependency graph stable when the team updates business terminology, improves documentation, or reorganizes packages. This lesson explains how Spring Modulith identifies modules, how to configure id and displayName, how they relate to Named Interfaces and allowedDependencies, and a safe renaming workflow.

## 1. Two Concepts, Two Responsibilities

| Attribute | Module identifier | Display name |
|---|---|---|
| Purpose | Identify the module in the architectural model | Friendly name for readers to understand the module |
| Primary audience | Spring Modulith, dependency declarations, tooling | Documentation and diagram readers |
| Example | inventory | Inventory Management |
| Recommended format | Short, stable token, independent of presentation | Natural word or phrase, may contain spaces |
| When changed | May affect references to the module | Usually only affects presentation |
| Does it change the Java package? | Does not automatically change the package | No |
| Does it change business behavior? | Does not automatically change behavior | No |

The identifier answers the question: “Which module does this dependency point to?”. The display name answers the question: “What should we call this module so readers understand it?”.

Do not use the display name as a technical key. The display name can be adjusted to match documentation language, business terminology, or team organization without changing dependency references.

## 2. How Does Spring Modulith Identify Application Modules?

Spring Modulith discovers application modules from the package structure beneath the application's root package. By default structure, direct sub-packages of the application package typically become separate modules.

Example:

~~~text
com.acme.shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java
│   ├── InventoryAvailability.java
│   └── internal
├── order
│   ├── package-info.java
│   └── PlaceOrderService.java
└── catalog
    ├── package-info.java
    └── ProductCatalog.java
~~~

In this example, **inventory**, **order**, and **catalog** are modules discovered by package. If no explicit identifier is configured, the module name is usually derived from the module's root package name. Thus, **com.acme.shop.inventory** has a default identifier corresponding to **inventory**.

The package name and identifier are related by default convention, but they are not the same concept. When you need to maintain a stable identifier across package changes, you can declare an explicit **id** using **@ApplicationModule** if your project's Spring Modulith version supports that attribute.

## 3. Configuring id and displayName with @ApplicationModule

The **@ApplicationModule** annotation is placed on a package, typically in **package-info.java**.

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

Here:

- **id = "inventory"** sets the module identifier used in architectural references.
- **displayName = "Inventory Management"** sets the presentation name for readers.
- The Java package remains **com.acme.shop.inventory**.
- Class names and module behavior do not automatically change.

You can add other **@ApplicationModule** attributes, such as **allowedDependencies**, in the same package declaration. Keep the module's metadata in one easy-to-find location so reviewers can understand identity and dependency policy together.

Example:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management",
        allowedDependencies = { "catalog" }
)
package com.acme.shop.inventory;
~~~

The example above illustrates a module declaring allowed dependencies. The referenced module's identifier must match the provider's identity in the Spring Modulith model.

## 4. Where Is the Identifier Used?

The identifier is the technical name used to reference a module in architectural metadata. One of the most visible places is **allowedDependencies**.

Suppose the **order** module is allowed to call the API of **inventory**:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.order;
~~~

Here, **inventory** is the module identifier. It is not the display name **Inventory Management**, nor is it the full name **com.acme.shop.inventory**.

If the provider declares:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "stock",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

then the consumer needs to reference the **stock** identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "stock"
)
package com.acme.shop.order;
~~~

If **inventory** is still used in the dependency declaration, the metadata references an identifier different from the one the provider exposes. Verification may report an invalid or undeclared dependency as expected.

## 5. Display Names Serve Documentation and Readability

The display name is a label that expresses business meaning. This name is useful when generating module documentation, diagrams, or architectural reports so readers do not have to interpret package tokens.

Example:

| Package | Identifier | Display name |
|---|---|---|
| com.acme.shop.inventory | inventory | Inventory Management |
| com.acme.shop.order | order | Order Processing |
| com.acme.shop.catalog | catalog | Product Catalog |
| com.acme.shop.customer | customer | Customer Accounts |

A good display name:

- Describes the business capability or responsibility.
- Is easy for developers, architects, and reviewers to understand.
- Does not contain implementation details such as repository or framework names.
- Can be changed when business terminology changes.
- Must not be used in place of the identifier in dependency declarations.

For example, **Inventory Management** is clearer than **InvMod**, but neither should become a value in **allowedDependencies**. There, a stable identifier such as **inventory** should be used.

## 6. Does Changing the Display Name Affect Dependencies?

Typically, changing **displayName** alone does not change the module identity and does not require updating **allowedDependencies** or Named Interface references.

Before:

~~~java
@ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

After:

~~~java
@ApplicationModule(
        id = "inventory",
        displayName = "Stock Management"
)
package com.acme.shop.inventory;
~~~

The consumer still references:

~~~java
@ApplicationModule(allowedDependencies = "inventory")
package com.acme.shop.order;
~~~

This is a presentation change. However, if the display name is used by a documentation system, dashboard, or internal tool as a key instead of a label, that system could be affected. Integration design should use the identifier as the key and the display name as the display content.

## 7. What Is the Impact of Changing an Identifier?

Changing an identifier is a technical metadata change. All consumers or tools referencing the old identifier must be reviewed.

Example of changing **inventory** to **stock**:

Before:

~~~java
@ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

Consumer:

~~~java
@ApplicationModule(allowedDependencies = "inventory")
package com.acme.shop.order;
~~~

After:

~~~java
@ApplicationModule(
        id = "stock",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

The consumer must update:

~~~java
@ApplicationModule(allowedDependencies = "stock")
package com.acme.shop.order;
~~~

In addition to **allowedDependencies**, search for all references to the old identifier in:

- Named Interface dependencies, such as **inventory::events**.
- Architecture tests and fixtures.
- Documentation generation or module analysis tools.
- Internal scripts or reports that use the module identifier.
- Design documentation and code examples.

Changing the identifier does not automatically rename Java packages. If you also want to change the package from **inventory** to **stock**, that is a separate change that can affect imports, component scanning, persistence mapping, module detection, and consumer source code.

## 8. Identifier and Named Interface

A Named Interface exposes a sub-package as a named part of a module's API. When a consumer references a Named Interface, the dependency identifier typically takes the form:

~~~text
<module-identifier>::<named-interface>
~~~

Provider example:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.inventory.events;
~~~

The provider module has the identifier **inventory**. A consumer that wants to depend on the event API declares:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::events"
)
package com.acme.shop.order;
~~~

There are two independent parts here:

- **inventory** is the module identifier.
- **events** is the Named Interface name.

The display name **Inventory Management** does not appear in the dependency string.

If the display name changes, **inventory::events** remains unchanged. If the identifier is changed to **stock**, the dependency reference must change to **stock::events**. If the Named Interface name is changed from **events** to **domain-events**, the consumer must reference **inventory::domain-events** or the corresponding new identifier.

## 9. The Identifier Is Not the Display Name of a Named Interface

Do not confuse these three concepts:

| Value | Example | Role |
|---|---|---|
| Module identifier | inventory | Identifies the module |
| Module display name | Inventory Management | Module name for readers |
| Named Interface name | events | Identifies a group of exposed APIs in the module |

The dependency **inventory::events** combines the module identifier and the Named Interface name. It is not a string concatenated from the display name.

Semantically incorrect example:

~~~java
@ApplicationModule(
        allowedDependencies = "Inventory Management::events"
)
package com.acme.shop.order;
~~~

Correct example when the provider's identifier is **inventory**:

~~~java
@ApplicationModule(
        allowedDependencies = "inventory::events"
)
package com.acme.shop.order;
~~~

## 10. When Should You Declare an Explicit id?

If the package name is stable and already reflects the capability well, the default identifier is usually sufficient. There is no need to add metadata just to repeat a value that adds no extra meaning.

Consider an explicit **id** when:

- The package may be renamed, but you want to preserve the module's logical identity.
- The technical package name does not match the module name you want to use in the dependency graph.
- There is migration history from an older module/package.
- Multiple tools or documents depend on a stable token.
- You want to decouple the package structure from the module's technical name.

Example new package:

~~~text
com.acme.shop.stock
~~~

While keeping the identifier **inventory**:

~~~java
@ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management"
)
package com.acme.shop.stock;
~~~

The consumer continues to declare:

~~~java
@ApplicationModule(allowedDependencies = "inventory")
package com.acme.shop.order;
~~~

This decouples logical module identity from the package name. However, a package rename still needs to be handled in source code and other framework mechanisms; **id** does not automatically fix imports or component scanning configuration.

## 11. When Is an Explicit id Not Needed?

You do not need to declare **id** if:

- The module package name is already stable.
- The default identifier is easy to understand and appropriate.
- There is no need to preserve logical identity when renaming packages.
- An explicit declaration only creates extra metadata to maintain.

For example, the package **com.acme.shop.order** can use the default identifier **order**. Without a special reason, you do not necessarily need to add **id = "order"** just to repeat the convention.

The rule of thumb is to customize identity only when there is a real architectural need. Do not use an explicit id simply to make every package-info.java longer without adding value.

## 12. Choosing a Stable Identifier

The identifier should represent the capability/module identity rather than implementation details.

Recommendations:

- Use a short, readable, and consistent token.
- Prefer stable business names such as **inventory**, **orders**, **catalog**.
- Avoid framework-coupled names such as **jpa**, **spring-data**, **hibernate**.
- Avoid team- or person-coupled names such as **team-a-stock**.
- Do not use display names with spaces as dependency keys.
- Avoid changing the identifier just to reword a documentation heading.
- If a module has many consumers, treat the identifier as part of the architecture requiring review when changed.

The identifier does not have to match the main class name or the database schema name. It identifies the application module in the modular monolith model.

## 13. Display Names Should Express Capability

The display name should answer what the module is responsible for. Avoid overly generic names or names that merely repeat technical names.

| Weak display name | Clearer display name |
|---|---|
| Common | Shared Reference Data if that matches the responsibility |
| Module 1 | Order Processing |
| InventoryModule | Inventory Management |
| Data | Product Catalog or the actual capability |
| Utils | The name of the capability the components actually provide |

Do not use a display name to mask a module with overly broad responsibilities. If a module contains multiple independent capabilities, the issue may lie in the module boundaries rather than the naming.

## 14. Combined Three-Module Example

Suppose the application has three modules:

~~~text
com.acme.shop
├── inventory
├── order
└── catalog
~~~

Metadata for inventory:

~~~java
@ApplicationModule(
        id = "inventory",
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

Metadata for order:

~~~java
@ApplicationModule(
        id = "order",
        displayName = "Order Processing",
        allowedDependencies = { "inventory", "catalog" }
)
package com.acme.shop.order;
~~~

Metadata for catalog:

~~~java
@ApplicationModule(
        id = "catalog",
        displayName = "Product Catalog"
)
package com.acme.shop.catalog;
~~~

Dependency graph:

~~~mermaid
flowchart LR
    O["order<br/>Order Processing"] --> I["inventory<br/>Inventory Management"]
    O --> C["catalog<br/>Product Catalog"]
~~~

In the diagram:

- The leading part or technical token is the identifier.
- The descriptive part is the display name.
- Arrows represent declared dependencies from consumer **order** to providers **inventory** and **catalog**.

Changing the display name of inventory does not change the arrows. Changing an identifier requires updating the related dependency declarations.

## 15. Verifying Identifiers with Module Verification

After configuring metadata or changing an identifier, run architecture verification in a test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Verification helps detect undeclared dependencies, dependency cycles, and access to packages not exposed according to module rules. It also helps catch metadata referencing mismatched module identifiers or Named Interfaces.

When a test fails after changing an id:

1. Check the provider's actual identifier.
2. Check the consumer's **allowedDependencies**.
3. Check whether the dependency uses the **module::interface** syntax.
4. Check whether the Named Interface is declared on the right package.
5. Check whether any consumer still uses the old identifier.

Do not fix it by opening up the entire module if the root cause is simply a dependency declaration still using the old name.

## 16. Safe Workflow for Changing a Display Name

If you only want to change the presentation name:

1. Identify the current package and module identifier.
2. Change only **displayName** in **package-info.java**.
3. Keep **id**, the package, and Named Interface names unchanged.
4. Verify that generated documentation or diagrams display the new name.
5. Run module verification to ensure metadata remains valid.
6. Review external dashboards or documentation if they store the display name.

You do not need to edit **allowedDependencies** just because the display name changed. If a dependency key had to be modified, check whether the team accidentally changed **id** or a Named Interface name at the same time.

## 17. Safe Workflow for Changing an Identifier

Changing an identifier has a broader scope of impact. Follow these steps:

1. **List all references:** find all **allowedDependencies**, Named Interface dependencies, tests, and tooling using the old identifier.
2. **Confirm the new identity:** ensure the new token is unique, stable, and accurately reflects the module.
3. **Update the provider:** declare the new **id** or adjust the package if the intent is also to rename the package.
4. **Update consumers:** replace dependency references with the new identifier.
5. **Update Named Interface references:** for example, change **inventory::events** to **stock::events** if the module id changed.
6. **Update documentation:** fix diagrams, reports, and guides using the old identifier.
7. **Run verification:** confirm the dependency graph and encapsulation are valid.
8. **Review rollout:** if metadata is consumed by multiple independent artifacts or tools, determine how to synchronize them.

In an application built and deployed together, updating providers and consumers in the same change is usually straightforward. If consumers or tooling are released independently, the identifier can be part of a contract requiring migration.

## 18. Distinguishing Identifier Changes from Package Changes

These two operations can go together, but they are not equivalent.

| Operation | Primary impact |
|---|---|
| Change display name | How the module name is presented |
| Change explicit identifier | Metadata and dependency references using the identifier |
| Change base package | Java packages, imports, module detection, and framework scanning |
| Change Named Interface name | Dependency references of the form **module::interface** |

Example:

- Keep package **com.acme.shop.inventory**, change id from **inventory** to **stock**: Java packages do not change, but dependency references do.
- Change package to **com.acme.shop.stock**, keep id **inventory**: Java packages change, while id-based dependency references can stay unchanged.
- Change display name to **Stock Management**: does not change package, id, or Named Interface.

Before reviewing a renaming PR, ask the author to clearly state which of these four values they are changing.

## 19. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using display name in **allowedDependencies** | Dependency reference does not match identifier | Use module id |
| Thinking changing display name changes module identity | Confusion between label and key | Keep id separate and stable |
| Changing id but forgetting consumers | Dependency metadata references the old name | Search and update all references |
| Changing package and assuming explicit id fixes imports | Code or framework scanning still fails | Handle package migration separately |
| Using display name as a key in tooling | Presentation changes can break links | Use id as key, display name as label |
| Setting id to a framework name | Identity tied to implementation detail | Choose a business capability name |
| Confusing Named Interface name with display name | Incorrect dependency string | Use **module-id::interface-name** |
| Opening a module to bypass an identifier error | Weakens encapsulation | Fix the dependency metadata |

## 20. Module Metadata Review Checklist

- [ ] The module's root package is correctly identified.
- [ ] The default identifier or explicit **id** is clearly understood.
- [ ] The identifier is short, stable, and independent of display name.
- [ ] The display name accurately expresses the business capability.
- [ ] **allowedDependencies** uses the identifier, not the display name.
- [ ] Named Interface references use the correct **module-id::interface-name** format.
- [ ] Display name changes do not trigger unnecessary dependency changes.
- [ ] Identifier changes update all related consumers and tooling.
- [ ] Package renames are evaluated as a separate change.
- [ ] Application module verification passes after the change.
- [ ] Architectural documentation shows the new name and keeps technical links accurate.

## 21. Conclusion

The module identifier and display name differ in purpose. The identifier is the technical name for Spring Modulith and consumers to reference an application module in dependency metadata. The display name is a friendly label helping readers understand which capability the module is responsible for. **@ApplicationModule** lets you configure **id** and **displayName**; if an explicit id is not set, identity is typically derived from the module's package name by default convention.

Use stable identifiers in **allowedDependencies** and Named Interface references, while reserving display names for documentation and diagrams. Changing a display name generally does not alter the dependency graph; changing an identifier requires updating technical references. Changing a package is a separate task that affects source code and module detection. Clearly distinguishing these four values helps the team adjust presentation or package organization while maintaining control over module identity and dependencies between application modules.

## References

- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
