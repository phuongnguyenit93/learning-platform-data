# Avoiding Duplicate or Ambiguous Identifiers

Spring Modulith assigns a logical identifier to each Application Module to reference the module in dependency rules, metadata, and supporting tools. By default, the identifier is derived from the module's package location in the discovered structure. This naming scheme is convenient when an application has a single clear root package, but it can cause collisions or confusion when an application scans multiple root packages, has nested modules, or changes package structure.

To avoid confusion, distinguish **module identifier**, **base package**, and **display name**. When the default name is not clear enough, you can set the identifier using **@ApplicationModule(id = "...")** or enable fully qualified module names at the application level. This lesson explains how to choose an approach, update dependency references, and verify identifier uniqueness.

## 1. Identifier, Base Package, and Display Name Are Three Different Concepts

An Application Module has at least three pieces of information to distinguish:

| Concept | Meaning | Example |
|---|---|---|
| Base package | Root package containing the module's source code | **com.acme.shop.orders** |
| Identifier | Logical name for Spring Modulith to identify and reference the module | **shop-orders** |
| Display name | Human-readable name used when displaying or generating documentation | **Shop Orders** |

The identifier is not a class name, a Maven artifact name, or a display name. It is the module's logical key in the Spring Modulith model. For example, a module can reside at **com.acme.shop.orders**, have the identifier **shop-orders**, and the display name **Shop Orders**.

**displayName** primarily serves display and documentation. Changing the display name is not a way to resolve identifier collisions. Conversely, changing the identifier can affect places referencing the module by that logical name, such as **allowedDependencies** or **sharedModules**.

## 2. How Are Default Identifiers Derived?

Spring Modulith discovers modules based on the package structure and application root. Default identifiers are created from the module's relative location under the scanned root package. For a simple module directly beneath the root, the identifier usually matches the final package name.

Example:

~~~text
com.acme.shop                 <- application root
├── orders                    <- module identifier: orders
├── inventory                 <- module identifier: inventory
└── payments                  <- module identifier: payments
~~~

For a module nested deeper inside a scanned root, the logical name may include the relative package portion. For instance, if the scanned root is **com.acme** and the module resides at **com.acme.shop.orders**, the default name may be **shop.orders**.

This helps avoid some duplication within the same package tree. However, when an application scans multiple root packages, modules with the same local name under different roots can still produce identical local identifiers.

## 3. Scenarios Causing Duplicate or Ambiguous Identifiers

Suppose an application aggregates two package regions:

~~~text
com.acme.shop
└── orders
    └── OrderManagement.java

com.acme.billing
└── orders
    └── InvoiceOrderManagement.java
~~~

The main application can use **@Modulithic(additionalPackages = "com.acme.billing")** so Spring Modulith discovers modules under both roots. If local module names are used, both **orders** packages could end up referenced by the identifier **orders**.

In that case, a declaration such as:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.shipping;
~~~

does not clearly indicate whether the consumer wants to depend on **shop.orders** or **billing.orders**. The module name becomes ambiguous to readers and can cause conflicts in the model.

Signs to watch for:

- Multiple **additionalPackages** or multiple root packages scanned together.
- Different roots having sub-packages with the same name such as **orders**, **users**, **catalog**, or **shared**.
- Nested modules having short names identical to modules in another branch.
- Dependency rules using overly generic names such as **core**, **common**, **api**, or **service**.
- Module names used in configuration, tests, or documentation that cannot be easily traced back to a base package.

## 4. Approach 1: Setting an Explicit Identifier with @ApplicationModule(id)

When you want a stable and business-meaningful identifier, set **id** in the metadata of the module's root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "shop-orders",
    displayName = "Shop Orders"
)
package com.acme.shop.orders;
~~~

The other module can use a separate identifier:

~~~java
@org.springframework.modulith.ApplicationModule(
    id = "billing-orders",
    displayName = "Billing Orders"
)
package com.acme.billing.orders;
~~~

Now, dependency references can clearly specify the target module:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "shop-orders"
)
package com.acme.shop.shipping;
~~~

If a consumer needs a Named Interface, combine the identifier with the interface name:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "shop-orders :: events"
)
package com.acme.shop.shipping;
~~~

In this example, **shop-orders** is the module's identifier and **events** is the Named Interface name exposed inside that module.

### Rules for Setting id

The Javadoc of **@ApplicationModule.id** specifies that the identifier must not contain the **::** delimiter. **ApplicationModuleIdentifier.of(…)** also requires a non-null, non-empty string that does not contain **::**.

Beyond framework constraints, apply a readable convention:

- Use lowercase letters and hyphens, such as **shop-orders**, **billing-orders**.
- Name after a capability or bounded context, not just a technical layer.
- Keep the identifier stable across package refactorings if the module's business identity does not change.
- Ensure every module in the same application model has a distinct identifier.
- Avoid embedding team names, personal names, deployment versions, or temporary details in identifiers.

Uniqueness is a design rule that should be verified in the application model. Do not rely on a duplicate name being automatically resolved as intended.

## 5. Declaring id in Kotlin

Kotlin does not use **package-info.java**. You can place **@ApplicationModule** on a metadata type located in the root package and mark that type with **@PackageInfo**:

~~~kotlin
package com.acme.shop.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@ApplicationModule(
    id = "shop-orders",
    displayName = "Shop Orders"
)
@PackageInfo
class ModuleMetadata
~~~

Place the metadata class in the module's exact root package. If placed in a sub-package, Spring Modulith may read metadata for a different package than the module you intended to configure.

## 6. Approach 2: Using Fully Qualified Module Names

If the issue stems from multiple root packages having sub-modules with colliding local names, you can configure the application to use fully qualified module names:

~~~java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(
    additionalPackages = "com.acme.billing",
    useFullyQualifiedModuleNames = true
)
@SpringBootApplication
public class ShopApplication {
}
~~~

With this configuration, default module names use the full package instead of local names. The two modules in the earlier example will be referenced as:

~~~text
com.acme.shop.orders
com.acme.billing.orders
~~~

Dependency rules can explicitly specify the full package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "com.acme.shop.orders"
)
package com.acme.shop.shipping;
~~~

If using a Named Interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "com.acme.shop.orders :: events"
)
package com.acme.shop.shipping;
~~~

Fully qualified names mode is especially useful when additional root packages may contain modules with the same local name. Switching this mode changes the naming convention of the entire application model; review **allowedDependencies**, **sharedModules**, and configurations currently using local names.

## 7. Should You Choose Explicit id or Fully Qualified Names?

The two approaches address slightly different needs:

| Need | Suitable choice |
|---|---|
| Want an identifier stable across package changes | **@ApplicationModule(id = "...")** |
| Multiple root packages have colliding local module names | **useFullyQualifiedModuleNames = true** |
| Want short module names expressing business capabilities | Explicit id |
| Want identifiers to reflect exact package locations | Fully qualified names |
| Have many modules added from external packages | Consider fully qualified names or explicit id |
| Only need a friendly name in documentation | **displayName** |

You do not need to set an explicit id for every module if default names are already unique and clear enough. Add explicit ids for modules at risk of collision or needing a stable identity across refactorings. If enabling fully qualified names, apply the same convention consistently for dependency references.

## 8. Identifiers Affect allowedDependencies and Named Interfaces

**allowedDependencies** references modules by logical identifier. When a module has an explicit id, consumers must use that id:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "shop-orders",
        "shop-orders :: events"
    }
)
package com.acme.shop.shipping;
~~~

Do not continue using the old package name or old local name after changing the id. The following references may become incorrect or ambiguous:

~~~java
// Old name or overly generic name, no longer appropriate after changing the identifier.
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.shipping;
~~~

When changing an identifier, find and update all places referencing it:

- **allowedDependencies** of consumers.
- **sharedModules** in **@Modulithic** or **@Modulith** metadata.
- Test configurations or test code referencing the module by name.
- Manually maintained architectural documentation and dependency diagrams.
- Runtime configurations or internal tools using the module identifier as a key.

Named Interfaces are still distinguished by **::**. Module identifiers must not contain **::** because the framework uses this delimiter to separate the module name from the interface name.

## 9. Do Not Use displayName to Resolve Identifier Collisions

The following example only changes the display name:

~~~java
@org.springframework.modulith.ApplicationModule(
    displayName = "Shop Orders"
)
package com.acme.shop.orders;
~~~

**displayName** does not replace the logical identifier. If two modules both have the logical name **orders**, setting their display names to **Shop Orders** and **Billing Orders** does not resolve collisions when referencing dependencies.

When you need to distinguish modules in configuration, use **id** or fully qualified module names. Use **displayName** for human readers in documentation, diagrams, and reports.

## 10. Inspecting Identifiers Across the Entire Application Model

After setting ids or changing the naming strategy, print the identifier, base package, and display name of each module:

~~~java
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierInspection {

    void printModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.stream().forEach(module ->
            System.out.printf(
                "id=%s | package=%s | displayName=%s%n",
                module.getIdentifier(),
                module.getBasePackage().getName(),
                module.getDisplayName()
            )
        );
    }
}
~~~

**ApplicationModule.getIdentifier()** returns the logical identifier. **getBasePackage()** shows the package owning the module, and **getDisplayName()** shows the name used for display. Comparing these three values helps detect:

- Two different packages having the same identifier.
- Overly generic identifiers making dependency rules hard to read.
- Identifiers unexpectedly changing after adding a root package.
- Display names confused with identifiers in configuration.

You can add an assertion protecting uniqueness:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleIdentifierTests {

    @Test
    void moduleIdentifiersAreUnique() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        List<String> identifiers = modules.stream()
            .map(module -> module.getIdentifier().toString())
            .toList();

        Set<String> uniqueIdentifiers = identifiers.stream()
            .collect(Collectors.toSet());

        assertThat(uniqueIdentifiers).hasSize(identifiers.size());
    }
}
~~~

This assertion turns the uniqueness rule into an explicit check. If the module list changes after adding a root package or refactoring, the test prompts the team to review the naming convention.

You can verify that an identifier resolves to the right module:

~~~java
var shopOrders = modules.getModuleByName("shop-orders");

assertThat(shopOrders).isPresent();
assertThat(shopOrders.get().getBasePackage().getName())
    .isEqualTo("com.acme.shop.orders");
~~~

**getModuleByName(…)** returns **Optional<ApplicationModule>**. Use it in tests to confirm that the identifier points to the intended base package, rather than merely confirming the name exists.

## 11. Verifying Dependencies After Changing Identifiers

After updating ids or enabling fully qualified names, run verification:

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

Verification helps detect dependency references that no longer match exposed modules/interfaces, alongside other structural rules such as internal package access and dependency cycles.

However, **verify()** cannot tell whether a short identifier is easy for the team to understand. Combine uniqueness tests, tests resolving identifiers to the right base packages, and reviews of dependency declarations.

## 12. Common Mistakes

**Using the same explicit id for multiple modules.** An identifier must unambiguously represent one module in the application model. Choose distinct ids and verify with a uniqueness test.

**Renaming a package and assuming the identifier will stay stable automatically.** When using default names, package refactoring or root package changes can alter logical names. Set an explicit id if the module identity needs to remain unchanged.

**Only changing displayName.** The display name does not change the logical identifier and cannot fix colliding dependency references.

**Putting :: into id.** That is the delimiter reserved for Named Interfaces. Identifiers must not contain this sequence.

**Enabling fully qualified names while keeping allowlists with local names.** After switching the naming strategy, review and update dependency references to full names.

**Only checking that an identifier exists.** A name can resolve yet still point to an unintended module. Also check the base package of the returned module.

**Naming ids after technical layers.** Names like **service**, **repository**, or **common** usually do not express capabilities and easily become ambiguous as the application grows.

## 13. Workflow for Choosing and Maintaining Module Identifiers

When designing or reviewing identifiers, follow this sequence:

1. Build **ApplicationModules** from the application class and list all discovered modules.
2. Record the identifier, base package, and display name of each module.
3. Check whether there are multiple root packages or modules with colliding local names.
4. If collisions only stem from multiple root packages, consider **useFullyQualifiedModuleNames = true**.
5. If you need short names that stay stable across refactorings, set an explicit **@ApplicationModule(id = "...")**.
6. Ensure the id is non-empty, does not contain **::**, and is unique in the application model.
7. Update **allowedDependencies**, **sharedModules**, and places referencing the module.
8. Write tests checking uniqueness and mapping of identifiers to the right base packages.
9. Run **ApplicationModules.verify()** to confirm the dependency graph remains valid.

A good identifier helps readers know which module is being referenced without guessing from a generic package name. When logical identity is managed clearly, dependency rules, module tests, architectural documentation, and runtime tools can share a consistent convention.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): Application Module discovery, module arrangement, and application-level configurations.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html): **id**, **displayName**, and **allowedDependencies** attributes.
- [Spring Modulith Javadoc — ApplicationModuleIdentifier](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleIdentifier.html): creation and constraints of logical identifiers.
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): **getIdentifier()**, **getBasePackage()**, and **getDisplayName()**.
- [Spring Modulith Javadoc — Modulithic](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html): **useFullyQualifiedModuleNames** and **additionalPackages**.
- [Spring Modulith Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): **stream()** and **getModuleByName()**.
