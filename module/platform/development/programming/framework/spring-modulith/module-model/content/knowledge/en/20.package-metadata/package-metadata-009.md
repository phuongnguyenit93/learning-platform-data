# Avoiding Separating Metadata from Package Structure

Spring Modulith builds its application module model from the application's package structure and the metadata attached to those packages. Therefore, package locations, module declaration annotations, and package documentation need to be organized consistently. When metadata is separated into a central configuration file, a spreadsheet, or a document detached from the source code, teams easily end up with an architectural description holding stale information after the actual structure changes.

In Java, `package-info.java` is the appropriate place to declare package annotations and write Javadoc for a package. Spring Modulith uses annotations like `@ApplicationModule` and `@NamedInterface` to understand module boundaries and exposed APIs. Placing metadata next to the package it describes lets developers see the architectural intent right where the source code is organized.

## 1. Which Package Does Metadata Belong To?

Suppose a retail application has `orders`, `inventory`, and `shipping` modules:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── InventoryManagement.java
│   ├── api
│   │   ├── package-info.java
│   │   └── StockAvailability.java
│   └── internal
│       ├── StockRepository.java
│       └── StockPolicy.java
└── shipping
    ├── package-info.java
    └── ShippingService.java
~~~

In this structure, metadata needs to answer questions tied to specific locations:

- Does the `com.acme.shop.inventory` package represent an application module?
- What display name or module type does the module have?
- Which modules is the module permitted to depend on?
- Is the `com.acme.shop.inventory.api` package an exposed named interface?
- Is the `internal` package an implementation detail of the owning module?

This information should live in the package it describes. Metadata for the inventory module goes in `inventory/package-info.java`; metadata for the api named interface goes in `inventory/api/package-info.java`; dependency metadata for shipping goes in `shipping/package-info.java`.

## 2. Using package-info.java for Package Annotations and Documentation

Java allows declaring package-level annotations. The `package-info.java` file must reside in the exact directory corresponding to the package. For example:

~~~java
/**
 * Manages inventory, checks stock availability, and reserves stock quantities.
 *
 * <p>The module exposes the business contracts needed by other modules.
 * Repositories and storage policies reside in internal packages.
 */
@org.springframework.modulith.ApplicationModule(
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

This file does two things directly tied to the package:

1. Javadoc describes the package's responsibility and scope.
2. `@ApplicationModule` provides metadata for Spring Modulith to model the module.

Place the file at:

~~~text
src/main/java/com/acme/shop/inventory/package-info.java
~~~

Do not place this file in the parent `com.acme.shop` package expecting the annotation to apply automatically to all subpackages. Package annotations apply to the package declared immediately after the annotation in the file.

If the module already has a `package-info.java`, add to or edit the contents of that file. A package has only one package declaration; do not create multiple `package-info.java` files for the same package or multiple separate package annotation declarations.

## 3. Placing Dependency Metadata on the Consuming Module

`allowedDependencies` describes the modules the current module is allowed to depend on. Therefore, this metadata belongs to the consumer's base package.

For example, the shipping module uses inventory's api named interface:

~~~java
/**
 * Coordinates shipping preparation and fulfillment.
 */
@org.springframework.modulith.ApplicationModule(
        displayName = "Shipping",
        allowedDependencies = "inventory::api"
)
package com.acme.shop.shipping;
~~~

This configuration resides in:

~~~text
src/main/java/com/acme/shop/shipping/package-info.java
~~~

Read the relationship in this direction:

~~~text
shipping  ─────depends on─────>  inventory::api
consumer                           provider
declares allowlist                 exposes named interface
~~~

Do not place `allowedDependencies = "inventory::api"` in inventory's `package-info.java` intending to grant access to shipping. If placed on inventory, the attribute describes the modules inventory is permitted to depend on.

When reviewing metadata, verify the rightful owner of the relationship: the consumer declares dependencies; the provider exposes APIs.

## 4. Exposing Named Interfaces Directly on the API Package

A module can expose a group of types in a subpackage using `@NamedInterface`. For example:

~~~java
/**
 * Inventory integration contracts for other modules.
 */
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
~~~

This file resides at:

~~~text
src/main/java/com/acme/shop/inventory/api/package-info.java
~~~

Types in this package can be used by consumers via the `inventory::api` named interface. For example:

~~~java
package com.acme.shop.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
~~~

Naming a package `api` does not expose that package on its own. The `@NamedInterface("api")` metadata is what declares the API group named api to the Spring Modulith model.

Similarly, if you want to expose another group of contracts, such as `spi`, place the corresponding annotation on that package:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
~~~

Only expose groups of contracts with a clear purpose. Do not mark `internal`, `persistence`, or `repository` packages as named interfaces just to work around a dependency error; identify the business API consumers actually need.

## 5. Keeping Package Structure and Metadata in Sync

Metadata is only accurate when the declared package exists and holds the right responsibility. For example, if `package-info.java` exposes the api named interface while the package has been renamed or moved, metadata and source code structure no longer match.

When changing structure, check these components together:

| Change | Metadata to Review |
|---|---|
| Renaming a module's base package | Package declaration in `package-info.java`, file location, and all references to the module |
| Renaming or moving a named interface | Package declaration, `@NamedInterface` annotation, and consumer `allowedDependencies` |
| Splitting one module into two modules | `@ApplicationModule` annotations on the new base packages and dependencies between modules |
| Merging two modules | Remove or merge module metadata, review consumers and still-used named interfaces |
| Changing identifier or display name | `id`/`displayName` values and places referencing the identifier in dependencies |
| Turning an internal package into an API | Contract design, named interface annotation, and package documentation |

Do not maintain a separate list of API packages in multiple places if it can be expressed directly via package annotations. If the project needs overview documentation, that documentation should be generated from the model or maintained as a reflection of the metadata in source code.

## 6. Do Not Confuse Package Metadata with Spring Runtime Configuration

Package annotations describe structure and architectural rules. They do not replace runtime configuration and do not create beans on their own.

| Information | Appropriate Place | Role |
|---|---|---|
| What the module is, display name, module type | Base package in `package-info.java` | Application module metadata |
| Which named interfaces are exposed | API package in `package-info.java` | API group metadata |
| What the consumer is allowed to depend on | Consumer's base package | Dependency constraint |
| Database URL, credentials, server port | `application.yml`, profiles, or environment | Runtime configuration |
| Bean implementation, constructor injection | Java classes and Spring configuration | Application behavior |
| Module diagrams and overview descriptions | Generated documentation or architectural docs | Presenting the model to readers |

For example, do not put a named interface name in `application.yml` expecting Spring Modulith to recognize it automatically. A named interface is package metadata and must be declared with an annotation on the corresponding package.

Likewise, `@ApplicationModule` does not replace `@Service`, `@Component`, or component scanning. A package may be an application module, yet beans still must be declared and discovered according to normal Spring configuration.

## 7. Choosing a Detection Strategy That Fits Metadata

Package structure and package annotations work together with the detection strategy to form the module model.

With the default `direct-subpackages` strategy, Spring Modulith recognizes direct subpackages of the package containing the application class. The `@ApplicationModule` annotation supplies additional metadata for the recognized module.

If the application selects the `explicitly-annotated` strategy, only packages annotated with `@ApplicationModule` or jMolecules `@Module` are selected as application modules. In that case, `package-info.java` becomes an essential part of the module detection convention.

Configuration example:

~~~properties
spring.modulith.detection-strategy=explicitly-annotated
~~~

When using this strategy, if you create a new business package and forget `package-info.java` with the module annotation, the package might not appear in the model. Therefore, the module creation workflow should include creating package metadata at the same time as the package and initial source code.

Do not mechanically add annotations to every subpackage. Packages like `internal`, `persistence`, or `adapter` are usually internal parts of a module, not independent application modules.

## 8. Complete Example with inventory and shipping

A minimal structure can be organized as follows:

~~~text
src/main/java/com/acme/shop
├── ShopApplication.java
├── inventory
│   ├── package-info.java
│   ├── InventoryManagement.java
│   ├── api
│   │   ├── package-info.java
│   │   └── StockAvailability.java
│   └── internal
│       └── StockAvailabilityService.java
└── shipping
    ├── package-info.java
    └── ShippingService.java
~~~

Provider metadata:

~~~java
@org.springframework.modulith.ApplicationModule(
        displayName = "Inventory Management"
)
package com.acme.shop.inventory;
~~~

API package metadata:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
~~~

Consumer metadata:

~~~java
@org.springframework.modulith.ApplicationModule(
        displayName = "Shipping",
        allowedDependencies = "inventory::api"
)
package com.acme.shop.shipping;
~~~

Exposed contract:

~~~java
package com.acme.shop.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
~~~

Consumer only references that contract:

~~~java
package com.acme.shop.shipping;

import com.acme.shop.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final StockAvailability stockAvailability;

    public ShippingService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    public void prepare(String sku, int quantity) {
        if (!stockAvailability.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock for shipping");
        }

        // Continue shipping workflow.
    }
}
~~~

In this example, metadata is placed in the exact package it describes: inventory owns its module metadata; inventory.api owns its named interface metadata; shipping owns its dependency allowlist.

## 9. Verifying Metadata with ApplicationModules

After organizing `package-info.java`, create an architecture test to verify the model:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesPackageMetadataAndModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks module rules against the detected model, including dependency cycles, internal package access, and declared dependency constraints.

When the test fails, check in order:

1. Is the application class's root package right?
2. Is the `package-info.java` file in the right package directory?
3. Does the package declaration in the file match the directory path?
4. Is `@ApplicationModule` placed on the module's base package?
5. Is `@NamedInterface` placed on the package it exposes?
6. Is `allowedDependencies` on the consumer's base package?
7. Do the module identifier and named interface name match the provider's metadata?

You can print the model to aid review:

~~~java
var modules = ApplicationModules.of(ShopApplication.class);
System.out.println(modules);
~~~

If metadata is not read as expected, first confirm `package-info.java` belongs to the right source set and is compiled alongside the application source code. Do not rush to create a central configuration file to compensate for an annotation placed on the wrong package.

## 10. Practices That Cause Metadata Drift

Several practices gradually detach metadata from structure:

- **Collecting all dependencies in a separate document:** the document can go stale when packages or modules change.
- **Putting all annotations in the application's root package:** package annotations do not automatically apply to subpackages.
- **Using folder names instead of named interfaces:** a package named `api` is not necessarily exposed if `@NamedInterface` is missing.
- **Placing the allowlist on the provider:** `allowedDependencies` belongs on the consuming module creating the dependency.
- **Creating `package-info.java` in the wrong source set:** test-only metadata may not appear in production artifacts; application architectural metadata should reside in main sources.
- **Using inconsistent naming conventions:** one place uses `inventory`, another uses `inventories` or a display name, making identifiers hard to track.
- **Failing to update metadata when refactoring packages:** the new structure and old annotations no longer describe the same design.

If the team needs a high-level catalog, generate documentation or diagrams from the Spring Modulith model. Keep annotations and package structure as the primary architectural source of truth, then use overview documentation to explain and present it.

## 11. Workflow When Creating or Changing Modules

So metadata is not forgotten during development, include it in the same workflow as package changes:

1. Identify the business responsibility and base package of the module.
2. Create the base package and `package-info.java` at the same time.
3. Write concise Javadoc describing responsibility, scope, and what the module owns.
4. Declare `@ApplicationModule` with the necessary metadata.
5. Create a separate API package if needed and mark it with `@NamedInterface`.
6. Declare `allowedDependencies` on the consumer's base package.
7. Place services, repositories, entities, and implementations in internal packages.
8. Run architecture tests to verify the model.
9. When renaming a package or interface name, update `package-info.java` and consumers in the same change.
10. Regenerate diagrams or architectural documentation if the project uses Documenter.

This workflow ensures metadata changes alongside the structure it describes. Reviewers can inspect the package, `package-info.java`, and related classes in the same pull request.

## 12. Package Metadata Review Checklist

- [ ] Each application module has a clear base package.
- [ ] `package-info.java` lives in the right directory and has a matching package declaration.
- [ ] Package Javadoc accurately describes module responsibility.
- [ ] `@ApplicationModule` is placed only on the module's base package.
- [ ] `@NamedInterface` is placed on subpackages that genuinely need exposure.
- [ ] `allowedDependencies` sits on the consumer's base package.
- [ ] Module identifiers and named interface names match between provider and consumer.
- [ ] Internal packages are not exposed just to make tests pass.
- [ ] Architectural metadata resides in production sources if needed at runtime.
- [ ] Architecture tests pass verification after changes.
- [ ] Overview documentation or diagrams are updated if module structure changed.

## 13. Hands-on Exercise

1. Create the base package `com.acme.shop.inventory` and `package-info.java` for the inventory module.
2. Write Javadoc describing inventory's responsibility and mark the package with `@ApplicationModule`.
3. Create the `inventory.api` package, place `StockAvailability` in it, and expose it with `@NamedInterface("api")`.
4. Create the `inventory.internal` package for implementations and repositories.
5. Create the shipping module with `package-info.java` and declare `allowedDependencies = "inventory::api"`.
6. Inject `StockAvailability` into `ShippingService` via constructor.
7. Try removing `@NamedInterface` from `inventory.api` and run the architecture test to observe the violation.
8. Restore the annotation, then try moving `allowedDependencies` to inventory's `package-info.java` and explain why the dependency direction is declared incorrectly.
9. Rename the `inventory.api` package or the named interface name, updating metadata and the consumer in a single change.
10. Review the package structure, `package-info.java`, and `verify()` output to prove metadata accurately describes the architecture.

After the exercise, you should be able to explain why `package-info.java` is the right place for package metadata, how `@ApplicationModule` and `@NamedInterface` attach to package structure, and why architectural metadata should be maintained right alongside the source code it describes.

## References

- [Application Modules – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [NamedInterface API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Verifying Application Module Structure – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/verification.html)
