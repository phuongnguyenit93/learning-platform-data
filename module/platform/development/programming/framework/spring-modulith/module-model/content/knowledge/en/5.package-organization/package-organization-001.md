# Package of the Main Application Class as the Root Package

The package location of the main application class in Spring Boot determines the default scope the framework uses to search for application components. Spring Modulith also relies on the provided application class to determine the root package when discovering application modules. Therefore, placing the class annotated with `@SpringBootApplication` in the proper root package is the foundational step so that component scanning and the module model see a consistent structure.

Within **SPRING_MODULITH_MODULE_MODEL**, we organize packages by business capability, define public APIs, and manage dependencies between modules in a modular monolith. The package of the main application class is the starting point for Spring Boot to scan beans and for Spring Modulith to discover the modules underneath.

## 1. What is the root package?

In a Spring Boot application, the main class is typically annotated with `@SpringBootApplication` and contains the `main` method to launch the application:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

The package `com.acme.shop` is the root package of the application class. Under the default configuration, `@SpringBootApplication` enables component scanning starting from the package containing this class and descending into its subpackages. Beans such as `@Component`, `@Service`, `@Repository`, and `@Controller` located within that scope can be detected and registered in the application context.

Spring Boot also uses the application package as the basis for several auto-configuration mechanisms, such as inferring the default package area for finding entities and repositories in their respective configurations. Therefore, the package of the main class affects whether the application finds the required components at startup.

Spring Modulith uses the application class as the reference point to discover the module structure. When calling:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

Spring Modulith determines the application package from `ShopApplication` and then identifies the application modules according to the package structure underneath. Therefore, the root package must cover all modules belonging to the same application.

## 2. Placing the application class in the common parent package of the modules

Suppose a sales system has three business capabilities: order management, inventory, and customers. An appropriate structure might be:

```text
com.acme.shop                         // root package
├── ShopApplication.java              // @SpringBootApplication
├── orders                             // application module
│   ├── OrderManagement.java
│   ├── web
│   └── internal
├── inventory                          // application module
│   ├── InventoryManagement.java
│   ├── api
│   └── internal
└── customers                          // application module
    ├── CustomerManagement.java
    └── internal
```

The `ShopApplication` class resides in `com.acme.shop`, which is the common parent package of `orders`, `inventory`, and `customers`. Because the modules are placed underneath the root package, component scanning can find their beans, and Spring Modulith can discover them from the same starting point.

By the default discovery convention, direct subpackages of the application package are application modules. Thus:

- `com.acme.shop.orders` is a module.
- `com.acme.shop.inventory` is a module.
- `com.acme.shop.customers` is a module.
- `com.acme.shop.orders.internal` is a subpackage belonging to the `orders` module; it does not itself become a peer module.

This allows a module to organize more deeply by implementation responsibility while preserving high-level business boundaries.

## 3. Why should the application class not be placed too deep?

Suppose the main class is placed in the `com.acme.shop.bootstrap` package:

```text
com.acme.shop
├── bootstrap
│   └── ShopApplication.java
├── orders
├── inventory
└── customers
```

In that case, the package containing `ShopApplication` is `com.acme.shop.bootstrap`. Default component scanning descends into `bootstrap` and its subpackages; sibling packages such as `orders`, `inventory`, and `customers` fall outside the default scope. As a consequence, beans may not be detected, leading to missing bean errors at startup.

Similarly, when using `ApplicationModules.of(ShopApplication.class)`, Spring Modulith takes the package of the application class as the basis for discovery. Modules located outside `com.acme.shop.bootstrap` do not belong to that root package tree, so the module model may miss the expected modules.

The clearest solution is to place the application class in the common parent package:

```text
com.acme.shop
├── ShopApplication.java
├── bootstrap
├── orders
├── inventory
└── customers
```

You can customize Spring Boot's component scanning scope with separate configuration, but expanding the scan packages does not automatically change the root package that Spring Modulith infers from the class passed into `ApplicationModules.of(...)`. If you customize the two mechanisms separately, you need to check both scopes to avoid a situation where Spring Boot sees the beans but the Modulith model does not see the modules.

## 4. Avoiding placing the application class too high

Placing the main class in a package that is too high can also cause a broader scanning scope than intended. For example, if the main class resides in `com.acme`, other subpackages such as `com.acme.reporting`, `com.acme.billing`, or `com.acme.identity` may be pulled into the scanning and discovery scope.

That can lead to:

- Beans from other applications being scanned into the current application context.
- Packages that do not belong to the sales system being mistaken for modules of the system.
- Boundaries between applications or bounded contexts becoming harder to define.
- Architecture verification detecting additional dependencies outside the desired scope.

Choose the smallest common parent package that covers all modules belonging to the application. In the example above, `com.acme.shop` is a more reasonable choice than `com.acme` or `com.acme.shop.bootstrap`.

## 5. Root package and business-oriented package organization

When using Spring Modulith, you should organize packages by feature or business capability (package by feature), rather than grouping all classes by technical layer at the top level.

Example of a structure by technical layer:

```text
com.acme.shop
├── ShopApplication.java
├── controller
├── service
├── repository
└── entity
```

Under the module discovery convention, `controller`, `service`, `repository`, and `entity` can be identified as separate modules. This split causes a business capability such as `orders` to be scattered across multiple top-level packages and prevents module boundaries from reflecting how the business operates.

Instead, organize by business capability first, and then split into layers inside each module:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── web
│   ├── application
│   ├── domain
│   └── internal
├── inventory
│   ├── web
│   ├── application
│   ├── domain
│   └── internal
└── customers
    ├── web
    ├── application
    ├── domain
    └── internal
```

In this organization, `orders`, `inventory`, and `customers` are the modules. The `web`, `application`, `domain`, and `internal` packages form the internal structure of each module. As a result, classes with the same business responsibility stay close together and can be controlled through a clear module API.

## 6. How to verify the root package and module model

When inspecting an existing application, confirm the package declared at the top of the main class file:

```java
package com.acme.shop;
```

Then compare it against the packages of the modules. Each expected module must reside underneath the root package. You can build the model and list the names of the discovered modules:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.stream()
    .map(module -> module.getName())
    .sorted()
    .forEach(System.out::println);
```

If the output is missing `orders`, `inventory`, or `customers`, check the package of the main class and the declared packages of the modules. Also verify that the package names in the source code match the expected directory locations and package structure.

To incorporate the architecture rules into tests, use `verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test verifies the module model discovered from the application class and checks the architectural rules enforced by Spring Modulith, such as invalid dependencies or dependency cycles. It helps catch package structures that do not match the defined boundaries early.

## 7. Checklist when choosing the package for the main application class

When creating a new project or refactoring, check for yourself:

1. The `@SpringBootApplication` class resides in the common parent package of the modules.
2. Business modules reside in direct subpackages of the root package.
3. Deeper subpackages are used for internal organization of each module.
4. Top-level packages reflect business capabilities, not just shared technical layers.
5. Do not place the application class in the default package or a subpackage that is too deep such that sibling modules fall outside the scope.
6. The root package is not so broad that it inadvertently includes other applications or bounded contexts.
7. `ApplicationModules.of(ShopApplication.class).verify()` runs successfully in the architecture test suite.

## 8. Common misconceptions

- **Assuming file location does not matter.** The declared package of the main class is the basis for the default scanning scope and module discovery.
- **Thinking expanding `scanBasePackages` alone is enough.** Spring Boot's component scanning configuration and the root package inferred by Spring Modulith are two separate concerns that must be checked independently.
- **Placing the main class inside a module's package.** This can leave peer modules outside the root package.
- **Splitting packages by controller/service/repository at the root level.** This split usually makes the module structure follow technical layers instead of business capabilities.
- **Placing the main class in a parent package that is too broad.** Scanning and discovery may pull in packages that do not belong to the application.
- **Assuming a module's subpackage is an independent module.** Deeper subpackages generally belong to the parent module; default module boundaries are determined at the level of direct subpackages of the application package.

## Conclusion

Place the class annotated with `@SpringBootApplication` in the smallest common parent package that covers the business modules. This layout ensures Spring Boot scans beans within the intended scope and helps Spring Modulith discover the right application package tree. From that root package, organize direct subpackages by business capability, keep deeper packages for internal details, and use `ApplicationModules.of(ShopApplication.class).verify()` to verify the structure.
