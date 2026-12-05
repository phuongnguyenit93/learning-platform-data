# Initializing by Base Package Name

For Spring Modulith to analyze an application's structure, you first need to tell it where the application's **base package** is located. From this base package, Spring Modulith finds the application modules and builds a model of those modules along with the dependency relationships between them.

The Spring Boot bootstrap class is usually the most convenient anchor point. If the `ShopApplication` class resides in the `com.example.shop` package, you can initialize the model using `ApplicationModules.of(ShopApplication.class)`. Spring Modulith takes the package of the passed class as the base package to discover the modules beneath it.

## 1. The Base Package Defines the Discovery Scope

Suppose a sales application has the following structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       ├── ProductEntity.java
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

In this example:

- `com.example.shop` is the base package of the application.
- `com.example.shop.catalog`, `com.example.shop.orders`, and `com.example.shop.inventory` are direct sub-packages, corresponding to three application modules under the default detection strategy.
- Deeper packages such as `catalog.internal` and `orders.internal` belong to the parent module's scope; they typically contain internal implementation code.

The base package serves as the reference point where Spring Modulith begins analysis. It is not an additional business application module. Therefore, choosing the right base package determines which packages are included in the architectural model.

## 2. Initializing with a Class Located in the Base Package

In a Spring Boot application, the class annotated with `@SpringBootApplication` is usually placed in the highest-level package containing the business packages:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

You pass this class to `ApplicationModules.of`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

`ApplicationModules.of(ShopApplication.class)` uses the package of `ShopApplication` — namely `com.example.shop` — as the base package. From there, Spring Modulith discovers the application modules beneath this package according to the active detection strategy.

Initializing with a `Class` is generally preferred because the IDE and compiler can track the referenced class. When renaming a package or moving the bootstrap class, you can use IDE refactoring tools to update references.

## 3. Initializing Directly with a Package Name

When you do not want to pass a class as an anchor point, you can specify the base package using a package name string:

```java
ApplicationModules modules = ApplicationModules.of("com.example.shop");
```

The two initialization approaches express the same intent if the `ShopApplication` class actually resides in `com.example.shop`:

```java
ApplicationModules fromApplicationClass =
        ApplicationModules.of(ShopApplication.class);

ApplicationModules fromPackageName =
        ApplicationModules.of("com.example.shop");
```

With the string approach, the package name must be exact and must be the common package containing the modules to analyze. If you change the package structure and forget to update the string, the model may analyze the wrong scope or fail to find the desired modules. Therefore, in application test code, passing the root class is usually easier to maintain.

## 4. Putting Initialization into Architecture Tests

After creating the model, you can instruct Spring Modulith to verify architectural rules using `verify()`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test does not need to start the entire Spring Application Context. `ApplicationModules` analyzes the structure of classes on the classpath based on the base package, and `verify()` then checks the module rules enforced by Spring Modulith, such as dependency cycles and non-compliant internal package access.

When the test succeeds, you gain an extra safeguard for module boundaries in your build pipeline. If a change causes `orders` to depend directly on an internal package of `catalog`, or introduces a dependency cycle between modules, the test can detect the violation and report an error for the team to fix.

## 5. Choosing the Base Package Properly

When placing the bootstrap class or choosing a package name, ensure the base package is a common ancestor of the application modules to analyze.

For example, if the passed class resides in `com.example.shop.orders`, Spring Modulith will use that package as its starting point. In that case, `catalog` and `inventory` fall outside this package scope, so they will not be discovered as sibling modules of the application. This is why you should not place the anchor class inside a business sub-package if the goal is to analyze the entire application.

Some common mistakes:

| Configuration | Possible Consequence | Resolution |
|---|---|---|
| Passing a class located in a sub-package such as `com.example.shop.orders` | The discovery scope is narrowed to that package | Pass the bootstrap class or an anchor class located in `com.example.shop` |
| Using an outdated package string after restructuring source code | Modules are not found or are missed | Update the package name; consider using a `Class` reference |
| Placing modules in packages that do not share the chosen base package | Some modules fall outside the analysis scope | Organize modules under a common package or choose a base package that encompasses them |
| Treating deeply nested packages as sibling modules | Module breakdown differs from the intended structure | Place modules in direct sub-packages; keep deeper implementation packages inside the parent module |

If an application has multiple independent root packages, review your package organization to establish a common package that aligns with the application boundary. At the same time, ensure Spring Boot's component scan configuration covers all components that need to run; Spring Modulith's discovery scope and component scan scope both relate to package organization, but they serve two different purposes.

## 6. Separating Model Initialization and Rule Verification

`ApplicationModules.of(...)` creates the module model from the base package. This call alone does not replace the architectural verification step. To verify the rules, call `verify()` as shown in the test example.

You can keep the following sequence in mind:

```text
Choose base package
        |
        v
ApplicationModules.of(...)
        |
        v
Discover application modules
        |
        v
ApplicationModules.verify()
        |
        v
Check dependency rules and module boundaries
```

In practice, start by placing the `@SpringBootApplication` class in the application's base package, then use `ApplicationModules.of(ShopApplication.class).verify()` in an architecture test. When the package structure changes, this test helps detect choosing the wrong base package or changes that violate module boundaries early.
