# Named Interfaces as Additional Module API Regions

In a Spring Boot application structured as a modular monolith, each module needs clear boundaries: which components other modules are allowed to use, and which parts must remain internal implementation details. Spring Modulith treats a module's root package as its default API. However, a module sometimes needs to place public contracts in sub-packages to keep the source code structure easier to understand. **Named interfaces** let you declare those sub-packages as additional API regions of the module.

This concept helps the module model accurately reflect the domain architecture: a module owns its data and workflows, while other modules depend only on the contracts that the owner explicitly publishes. When combining named interfaces with dependency rules, you can verify those boundaries with Spring Modulith instead of relying solely on team conventions.

## Why does a module need a named interface?

Suppose an application has an `inventory` module that manages products and stock. The `orders` module needs to look up product information when creating an order. One way to organize this is to place all public types directly in the root package `com.acme.inventory`. That approach is simple at first, but the root package can easily become cluttered with too many classes and interfaces.

You can separate the product lookup contract into the `com.acme.inventory.catalog` package. Under Spring Modulith's package conventions, ordinary sub-packages belong to the internal implementation of a module. Therefore, merely moving a `public` interface into a sub-package is not enough to declare it as an API that other modules are allowed to use. You need to mark that package with `@NamedInterface`.

Example source code structure:

```text
com.acme
├── Application.java
├── inventory
│   ├── InventoryService.java
│   ├── catalog
│   │   ├── package-info.java
│   │   ├── ProductCatalog.java
│   │   └── ProductView.java
│   └── internal
│       └── StockRepository.java
└── orders
    ├── package-info.java
    └── OrderService.java
```

In this example, `com.acme.inventory` is the root package of the `inventory` module. The `com.acme.inventory.catalog` package contains the product lookup contract and will be published as a named interface. The `com.acme.inventory.internal` package remains an internal implementation detail. The `orders` module can use the contract in `catalog` when its dependency rules permit it.

## How does a named interface extend a module's API?

You can think of a module's API as consisting of two parts:

- The default API located in the module's root package.
- Additional APIs located in sub-packages marked with `@NamedInterface`.

Unpublished sub-packages continue to be internal regions. Having the `public` keyword on a class only determines accessibility in the Java language; it does not automatically turn the containing package into a public API under Spring Modulith's module model.

A named interface has its own name so that consuming modules can declare the exact API region they need. This name also helps readers understand the purpose of the contract, such as `catalog`, `reporting`, or `spi`. The name should represent a stable group of responsibilities rather than describing just one specific class name.

A named interface is an architectural concept of Spring Modulith. It is not the Java Platform Module System (`module-info.java`), nor does it automatically create REST endpoints or runtime security mechanisms. It describes the API between application modules so that Spring Modulith can analyze and verify the dependency structure.

## Declaring a named interface with `@NamedInterface`

To publish the `catalog` package, create or update the `package-info.java` file in that package:

```java
@org.springframework.modulith.NamedInterface("catalog")
package com.acme.inventory.catalog;
```

The package-level annotation tells Spring Modulith that the types in `com.acme.inventory.catalog` belong to a named interface called `catalog` of the `inventory` module.

Example contract that the `orders` module needs to use:

```java
package com.acme.inventory.catalog;

public interface ProductCatalog {

    ProductView findBySku(String sku);
}
```

```java
package com.acme.inventory.catalog;

public record ProductView(String sku, String name) {}
```

`ProductCatalog` is the entry point that other modules need to know about. `ProductView` is the data type accompanying the contract. Types published in a named interface should be designed as a stable API: containing only the operations and data that consuming modules actually need. Do not expose repositories, internal entities, or workflow orchestration classes in the API just because they are convenient to reuse.

## Restricting dependencies to a named interface

When a consuming module wants to restrict its dependency to a specific named interface, declare `allowedDependencies` on the consuming module's root package. For example, `orders` only needs the `catalog` region of `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::catalog"
)
package com.acme.orders;
```

The `inventory::catalog` syntax has two parts: `inventory` is the name of the target module being depended on, and `catalog` is the name of the named interface being used. The module name in the example is the default name inferred from the module package `com.acme.inventory`.

After this declaration, code in the `orders` module can use the published type:

```java
package com.acme.orders;

import com.acme.inventory.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final ProductCatalog productCatalog;

    OrderService(ProductCatalog productCatalog) {
        this.productCatalog = productCatalog;
    }

    void checkProduct(String sku) {
        var product = productCatalog.findBySku(sku);
        // Continue processing the order using data from the public contract.
    }
}
```

The example above illustrates the dependency direction: `orders` calls a contract owned by `inventory`. The concrete implementation of `ProductCatalog` remains the responsibility of the `inventory` module; the `orders` module does not need to know about the internal repository or warehousing workflow.

If a consuming module needs multiple API regions from the same module, you can list the corresponding named interfaces in `allowedDependencies`. Only open access according to actual needs. Declaring the whole module without restricting the interface makes the dependency contract broader than necessary when the design goal is to control each API region individually.

## Verifying boundaries with Spring Modulith

Declaring annotations only describes architectural intent. You need to run verification checks to detect code that depends across invalid boundaries. Spring Modulith provides `ApplicationModules` to analyze the module structure and `verify()` to check architectural rules.

Example of an architecture test:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the application class located in the root package used to discover modules. When the test runs, Spring Modulith analyzes the discovered modules and checks constraints such as disallowed dependencies, access to internal components, and dependency cycles between modules. If `orders` directly accesses `com.acme.inventory.internal.StockRepository`, the architecture test can point out that the module is using an internal type instead of a published API.

This test should be run regularly in the build process, especially after moving packages, adding modules, or changing contracts. That way, an accidental change that exposes implementation details is caught immediately during development.

## Distinguishing named interfaces from related concepts

| Component | Role | Key takeaway |
|---|---|---|
| Module root package | Contains the module's default API | Does not need to be marked with `@NamedInterface` to be the default API |
| Sub-package with `@NamedInterface` | Publishes an additional named API region | Can be referenced using the `module::interface` syntax |
| Unpublished sub-package | Contains internal implementation details | Other modules should not depend directly on types here |
| `allowedDependencies` | Declares allowed module dependencies | Can specify a named interface instead of allowing broad dependencies |
| `ApplicationModules.verify()` | Verifies the module model | Turns architectural conventions into automatically runnable tests |

A named interface can also represent different groups of contracts. For example, `catalog` can be the API serving product lookup business logic, while `spi` can be a group of extension points for integration modules. Names do not impose design rules on their own; the meaning and responsibility of each API region should be agreed upon by the development team and expressed through the published types.

## Common design mistakes

**Only adding `public` and forgetting `@NamedInterface`.** The class can still be compiled by Java when imported by another module, but Spring Modulith still treats an unpublished sub-package as internal. Check the `package-info.java` of the exact package containing the contract.

**Specifying the wrong module name or interface name.** The value in `allowedDependencies` must match the module name and the name assigned to `@NamedInterface`. For example, `inventory::catalog` will not point to an interface named `product-catalog`. When verification fails, double-check the module's root package and the annotation on the API package.

**Putting too many types into the API.** If you publish an entire package containing both contracts and implementation details, consuming modules may gradually depend on components that the owning module wants to change freely. Keep API packages small, with clear responsibilities, and containing only the types needed for inter-module communication.

**Treating named interfaces as a way to bypass all dependency rules.** Publishing an API does not permit creating dependency cycles or arbitrarily using every other module. Dependency rules must still be declared and verified with `ApplicationModules.verify()`.

**Letting the contract depend on internal details.** A public interface that returns persistence entities or requires callers to pass repository-specific objects still couples consuming modules to the implementation. Favor data types and operations that express the ubiquitous domain language of the owning module.

## Workflow for applying in a module

When you need to let other modules use a piece of functionality located outside the root package, first identify the minimal contract that callers need. Place the contract and related data types in a sub-package with a clear responsibility, then mark the package with `@NamedInterface` using an understandable name. Next, declare `allowedDependencies` in the consuming module in the form `module::interface`, update the calling code to depend only on that contract, and run `ApplicationModules.of(Application.class).verify()`.

If verification reports access to an internal package, review the boundary: either the contract needs to be moved into a named interface, or the consuming module is taking on work that belongs to the owning module. If verification reports a disallowed dependency, confirm whether the caller truly needs that API region and only declare the corresponding dependency permission when the architecture allows it.

A good named interface helps readers answer three questions: which module owns the contract, which parts other modules are allowed to use, and which implementation details remain behind the boundary. When those answers are clear, a modular monolith application can grow new features while modules retain their autonomy and ability to change internally.
