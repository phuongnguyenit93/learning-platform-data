# Module Dependencies on Types Not Assigned to Any Module

When Spring Modulith checks architecture, not every Java type used by an application module belongs to another application module. A type might reside directly in the application's root package, or outside the packages recognized as modules. Spring Modulith treats such types as **code not assigned to any application module**.

The key point is that the `allowedDependencies` rule controls dependencies between application modules. Under the default model, code inside a module can still reference types that do not belong to any module, even if the module has declared an allowed dependency list. Therefore, you need to understand which module a type belongs to before interpreting verification results.

## 1. Why do types exist outside any application module?

Under the default detection strategy, the package containing the `@SpringBootApplication` class is the application root package. Its direct sub-packages are recognized as application modules. Types residing directly in the application root package do not automatically form a business module.

For example:

```text
com.example.shop                    # Application root package
├── ShopApplication.java
├── RequestMetadata.java             # Does not belong to any application module
├── catalog                          # Application module
│   └── ProductCatalog.java
└── orders                           # Application module
    └── internal
        └── OrderService.java
```

In this example:

- `com.example.shop.catalog` is the base package of the `catalog` module.
- `com.example.shop.orders` is the base package of the `orders` module.
- `com.example.shop.RequestMetadata` resides directly in the application root package, so it belongs to neither `catalog` nor `orders`, nor does it form a third module on its own.

Spring Modulith builds the module model from the package arrangement. Hence, a type can be used normally in Java without being assigned to an application module in the architectural model.

## 2. Dependencies on unassigned types

Suppose `RequestMetadata` is a plain Java data type placed in the application root package:

```java
package com.example.shop;

import java.util.UUID;

public record RequestMetadata(UUID requestId, String source) {
}
```

The `orders` module can use this type:

```java
package com.example.shop.orders.internal;

import com.example.shop.RequestMetadata;

class OrderService {

    void createOrder(RequestMetadata metadata) {
        // Process the order with the request metadata.
    }
}
```

From Java's standpoint, this is an ordinary type reference. From Spring Modulith's standpoint, `RequestMetadata` does not belong to any application module, so this reference does not create a dependency relationship from `orders` to another module.

This is useful for small foundational or infrastructure types that are shared without carrying independent business responsibility. However, the fact that a type is not assigned to a module does not make it a public module API. It simply lies outside the module boundaries that Spring Modulith models.

## 3. allowedDependencies still permits non-module types

A module can declare the list of modules it is allowed to depend on using `@ApplicationModule` in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

This declaration restricts code in `orders` to depend only on the `catalog` module among application modules. Types not assigned to any application module, such as `com.example.shop.RequestMetadata`, are still permitted to be referenced.

The cases can be distinguished as follows:

| Type referenced by `orders` | Belongs to an application module? | Result under the allow-list above |
|---|---|---|
| `com.example.shop.catalog.ProductCatalog` | Yes, belongs to `catalog` | Allowed |
| `com.example.shop.inventory.StockAvailability` | Yes, belongs to `inventory` | Rejected because `inventory` is not allowed |
| `com.example.shop.RequestMetadata` | Does not belong to any module | Allowed |
| `java.util.UUID` | Not an application module of the application | Does not create a dependency between application modules |

Thus, `allowedDependencies` is not a list of every package or library that code may import. It is an allow-list for the application modules recognized by Spring Modulith.

## 4. Types in a direct sub-package will be treated as a module

A common misconception is thinking that all shared types can be placed in a `shared` package without creating an extra module. Under the default detection strategy, that is not true if `shared` is a direct sub-package of the application root.

For example:

```text
com.example.shop
├── ShopApplication.java
├── shared
│   └── RequestMetadata.java
├── catalog
└── orders
```

Here, `com.example.shop.shared` is recognized as a separate application module. When `orders` references `RequestMetadata`, the model has a dependency from `orders` to `shared`. If `orders` has declared `allowedDependencies`, `shared` must be explicitly permitted:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"catalog", "shared"}
)
package com.example.shop.orders;
```

Conversely, if `RequestMetadata` sits directly in `com.example.shop`, it is not assigned to any `shared` module. Simply moving a type from the application root package down into a direct sub-package can change how Spring Modulith classifies dependencies on it.

## 5. Should all shared types be placed in the application root package?

Do not use the application root package as a dumping ground for every type that multiple modules want to share. Because dependencies on unassigned types remain permitted, placing business logic in the root package can prevent important dependency relationships from showing up as module dependencies.

Choose a location based on the type's responsibility:

| Type category | Appropriate organization |
|---|---|
| Application-level startup and configuration classes | Can be placed in the application root package |
| Small, neutral technical metadata without business ownership | Can be placed at the root if truly shared and not warranting its own module |
| Types or logic with clear business responsibility | Place inside the business module that owns them |
| Shared contracts meaningful independently across multiple modules | Consider a `shared` module with clearly defined API and responsibilities |
| Types from the JDK or external libraries | Manage as external dependencies; they are not application modules of the app |

If you create a `shared` module, keep it focused on genuinely shared abstractions and do not let it depend back on business modules. A shared module depending on `orders` while `orders` also depends on `shared` creates a cycle and defeats the purpose of boundaries.

Avoid turning `common` or `shared` into a catch-all for everything without an owner. A good shared module should have clear contracts, small scope, and an easily explainable dependency direction.

## 6. How to inspect dependencies in the model

You can build the model and check architectural rules using `ApplicationModules.verify()`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

During verification, Spring Modulith analyzes references between types belonging to application modules. It detects inter-module dependencies, checks for cycles, and enforces the allow-list if a module declares `allowedDependencies`. References to unassigned types do not become dependencies on another application module.

When you need to inspect the structure, you can iterate over the discovered modules:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
```

This listing helps confirm whether `shared` is being recognized as a module. If a type resides directly in the application root package, it will not appear as a separate application module in the list.

## 7. How to handle dependencies on unassigned types

When you see a module depending on an unassigned type, answer these questions in order:

1. Which package is that type located in? Is it directly in the application root package or outside the scope of discovered modules?
2. Is that type merely neutral technical metadata/abstraction, or does it contain business rules?
3. If the type carries business responsibility, which module should own it? Should it belong to a dedicated application module with a clear API?
4. Once an owning module is established, have consuming modules declared the valid dependency in `allowedDependencies`?

For example, `RequestMetadata` carrying only request identification info can be a shared technical type. But if a `PricingPolicy` class holds product pricing rules, it should belong to the module owning pricing or catalog business logic, rather than being placed at the application root solely so multiple modules can import it conveniently.

Remember that a dependency that does not form a module edge is still a source-code-level dependency. Spring Modulith does not use module allow-lists to govern every Java reference to every type. Therefore, use the package tree to clarify ownership and use `ApplicationModules.verify()` to check modeled module boundaries.
