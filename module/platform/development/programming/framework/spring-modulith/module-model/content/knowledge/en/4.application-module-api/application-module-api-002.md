# Module Base Package, Display Name, and Identifier

When Spring Modulith discovers an application module, it creates an `ApplicationModule` model object to describe that module. This object provides several useful pieces of information, including the **base package**, **display name**, and **identifier**.

These three properties answer three different questions: which package the module owns, what name it should be called when displayed to humans, and what technical identifier identifies it in the architecture model. Understanding them clearly helps you read the module model, generate architecture documentation, and configure dependency rules accurately.

## 1. What is a Module Base Package?

A `base package` is the root package representing an application module. It includes the classes located directly in that package as well as any subpackages within the module's implementation scope.

For example, suppose an application has the root package `com.example.shop` and the following structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── ProductRepository.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderService.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockRepository.java
```

The base packages of the three modules are:

- `com.example.shop.catalog`
- `com.example.shop.orders`
- `com.example.shop.inventory`

Be careful to distinguish the **application root package** from a **module's base package**. `com.example.shop` is the starting point for Spring Modulith to discover the application; `com.example.shop.orders` is the base package specific to the `orders` module.

Spring Modulith uses the base package to determine which classes and packages belong to a module. For instance, `com.example.shop.orders.internal` still resides beneath the base package of `orders`, so it falls within the implementation scope of the `orders` module. Other modules should interact through the API that `orders` exposes rather than depending on details inside this subpackage.

## 2. What is Display Name Used For?

A `display name` is a human-friendly name. Package names are typically short and suited for source code and configuration; a display name can express the module's business responsibility more clearly.

You can declare a display name using `@ApplicationModule` in the `package-info.java` file in the module's base package:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management"
)
package com.example.shop.orders;
```

With this declaration, the module still has the base package `com.example.shop.orders`, while its display name is set to `Order Management`. You can set similar display names for the other modules:

| Module | Base package | Display name |
|---|---|---|
| `catalog` | `com.example.shop.catalog` | Product Catalog |
| `orders` | `com.example.shop.orders` | Order Management |
| `inventory` | `com.example.shop.inventory` | Inventory Management |

Display names are useful when generating diagrams, reports, or architecture documentation for development teams and readers who do not need to know package conventions. If no explicit display name is declared, Spring Modulith uses a default name based on the module name.

A display name is a presentation label. You should not use it as the basis for importing packages, declaring dependencies, or identifying modules in source code, because display text may change depending on phrasing or documentation language.

## 3. What is an Identifier?

An `identifier` is the technical identifier that the Spring Modulith model associates with an application module. It helps distinguish and reference a module within the architecture model, for example when reading the list of modules or the dependency relationships between them.

In a simple structure, the `orders` module typically has an identifier tied to the module name derived from the package. The identifier belongs to the module model and is generated according to Spring Modulith's identification structure. When working with identifiers, retrieve the value from the `ApplicationModule` object rather than constructing a string manually from the display name.

It is important not to conflate these three values:

| Property | Meaning | Example for the orders module |
|---|---|---|
| Base package | The root package that owns the module's source code | `com.example.shop.orders` |
| Display name | A readable name for documentation and UI | `Order Management` |
| Identifier | The technical identifier in the module model | The identifier of the `orders` module |

If you change the display name from `Order Management` to `Order Processing`, the module's package and identifier still need to remain consistent with the source code structure. Changing a display label is not a way to rename or move a module.

## 4. Reading Information from ApplicationModule

After initializing `ApplicationModules`, you can iterate through the discovered modules and read those three properties:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

for (ApplicationModule module : modules) {
    String basePackage = module.getBasePackage().getName();
    String displayName = module.getDisplayName();
    Object identifier = module.getIdentifier();

    System.out.printf("%s | %s | %s%n",
            basePackage, displayName, identifier);
}
```

In this example:

- `getBasePackage()` returns the package object owned by the module; `getName()` retrieves the full name of that package.
- `getDisplayName()` returns the module's display name, including the configured value or the default value.
- `getIdentifier()` returns the module's identifier in the Spring Modulith model.

The snippet above can be used to inspect the model during development or serve as input to an internal report-generation tool. When writing logic that depends on modules, prefer the APIs and configuration mechanisms provided by Spring Modulith instead of parsing strings printed by an example.

## 5. Common Misconceptions

| Misconception | Why It Is Incorrect | Correct Understanding |
|---|---|---|
| A module's base package is the application root package | A single application can contain multiple application modules | The application root package is the starting point for discovery; each module has its own base package |
| A display name is a package name | A display name can contain spaces, diacritics, and change based on documentation needs | The base package is the structural address in source code; the display name is a human-readable label |
| Identifier and display name can be used interchangeably | One value serves technical identification, while the other serves presentation | Use the identifier from the model for technical purposes and the display name for display purposes |
| A subpackage is always an independent application module | A subpackage may simply be part of the parent module's implementation | Determine module boundaries according to Spring Modulith's discovery strategy and configuration |

When a module has multiple subpackages, you should not assume each subpackage is a separate module. Inspect the discovered `ApplicationModules` model and verify the actual package structure.

## 6. Combining Properties When Reading the Architecture Model

The three properties can be used together to present a module in a way that is both accurate to the source code and easy for readers to understand. For example, an entry in an architecture table might display:

```text
Order Management
  Base package: com.example.shop.orders
  Identifier:   orders
```

Here, the display name helps readers understand the business responsibility; the base package shows the source code location; and the identifier lets you reference the module in the model. Illustrative identifier values should be obtained from `getIdentifier()` on the actual model rather than assuming the printed string always has the same form across every module structure.

When designing a Spring Boot application with Spring Modulith, keep base packages stable along business boundaries, choose concise and meaningful display names, and use the identifiers provided by Spring Modulith. Doing so keeps the module model readable, verifiable, and less dependent on ad-hoc naming conventions across different parts of the application.
