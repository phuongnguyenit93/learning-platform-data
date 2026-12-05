# Initializing ApplicationModules and Printing the Module Model

In this hands-on exercise, you will use Spring Modulith to build a module model from a Spring Boot application's packages, print each module to the console, and interpret the information provided by the model. This is the first step toward observing the structure of a modular monolith directly from your existing codebase.

`ApplicationModules` is an in-memory representation of the application modules detected from the codebase. It helps answer questions such as: which modules exist in the application, where each module's root package is located, which beans belong to which module, and which packages are exposed. Printing the model helps observe the structure; enforcing architectural rules still requires calling `verify()` separately.

## 1. Preparing the Sample Application

Create or choose a Spring Boot application with root package `com.acme.shop` and three business modules:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   └── InventoryService.java
└── customers
    └── CustomerService.java
```

Place the main application class in the root package so Spring Modulith can detect the module packages beneath it:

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

Under the default detection strategy, direct subpackages `orders`, `inventory`, and `customers` are recognized as application modules. If the main class lives in a different package, the model is built relative to the package of the class passed to `ApplicationModules.of(…)`; always confirm the right application class before analyzing the results.

## 2. Checking Required Dependencies

The module model lives in the `spring-modulith-core` artifact. If your project already uses `spring-modulith-starter-core`, this artifact is typically pulled in through the starter. This exercise only needs the core API to create and print the model.

If your project uses the Spring Modulith BOM, dependency declarations do not need individual versions. Maven example:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Or Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

If the project already includes the core starter, there is no need to declare `spring-modulith-core` again just to use `ApplicationModules`. Keep Modulith artifacts on the same version line managed by the BOM.

## 3. Creating ApplicationModules from the Application Class

Create a test class in `src/test/java/com/acme/shop/ModuleModelTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelTests {

    @Test
    void createsApplicationModuleModel() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        // The model has been created and can be traversed or queried.
    }
}
```

`ApplicationModules.of(ShopApplication.class)` instructs Spring Modulith to analyze the codebase relative to the package of `ShopApplication`. The result is an in-memory model, not a Spring `ApplicationContext`; this operation does not bootstrap beans or invoke business services.

You can use `var` to shorten the declaration:

```java
var modules = ApplicationModules.of(ShopApplication.class);
```

In applications with special package structures, `ApplicationModules.of(…)` also provides overloads accepting a package name or additional configuration. For standard Spring Boot applications, passing the application class ties the model to the application's true root package.

## 4. Printing Each Application Module to the Console

After creating the model, use `forEach(System.out::println)` to print each module's details:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelTests {

    @Test
    void printsApplicationModuleArrangement() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

`ApplicationModules` implements `Iterable<ApplicationModule>`, so you can use a `for` loop, `forEach`, or `stream()`. Each `ApplicationModule` has its own textual representation displaying the module's details.

An illustrative output might look like:

```text
## com.acme.shop.inventory ##
> Logical name: inventory
> Base package: com.acme.shop.inventory
> Spring beans:
  + ….InventoryService

## com.acme.shop.orders ##
> Logical name: orders
> Base package: com.acme.shop.orders
> Spring beans:
  + ….OrderService
  o ….internal.OrderRepository

## com.acme.shop.customers ##
> Logical name: customers
> Base package: com.acme.shop.customers
> Spring beans:
  + ….CustomerService
```

This is a condensed output to illustrate how to read it; class names, module ordering, and displayed lines depend on your actual codebase. `OrderRepository` in this example is assumed to be a Spring Data repository bean. The visibility marker in the output indicates whether a component belongs to the exposed API or internal implementation according to the module model. Always read the actual output from your application rather than assuming the lines will match the example verbatim.

## 5. Reading Information in the Module Model

When inspecting the output of each `ApplicationModule`, focus on the following sections:

| Field | Meaning | Question to check |
|---|---|---|
| Logical name | Module name recognized by Spring Modulith | Does the name accurately reflect the business responsibility? |
| Base package | Root package of the module | Does the package contain the right classes belonging to the module? |
| Spring beans | Spring beans discovered in the module | Are any beans placed in the wrong module? |
| Visibility | Whether the component is exposed or internal | Might consumers be depending on an implementation detail? |
| Named Interfaces | Subpackages exposed by name; inspect further in module metadata/API | Does each interface have a clear integration purpose? |

If `OrderRepository` sits in `orders.internal`, it should remain internal. Other modules should use the public API of `orders`, such as `OrderService` or an intentionally exposed interface.

## 6. Printing the Model in a Custom Format

When you need more concise logs or want to include details in a report, you can iterate over `stream()` and print each module's name and base package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleSummaryTests {

    @Test
    void printsModuleNamesAndBasePackages() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.stream()
                .sorted((left, right) -> left.getName().compareTo(right.getName()))
                .forEach(module -> printModule(module));
    }

    private void printModule(ApplicationModule module) {
        System.out.printf(
                "Module: %s | Base package: %s%n",
                module.getName(),
                module.getBasePackage().getName()
        );
    }
}
```

Here, `stream()` returns `ApplicationModule` instances; `getName()` retrieves the logical name, and `getBasePackage()` returns the module's base package. Sorting by name keeps the output deterministic and easy to compare across runs. If you just want the full output provided by Spring Modulith, `modules.forEach(System.out::println)` is simpler and reveals more details.

## 7. Looking Up a Specific Module

Beyond printing the entire model, you can look up a module by name or by Java type:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.inventory.InventoryService;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleLookupTests {

    @Test
    void looksUpModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule orders = modules.getModuleByName("orders")
                .orElseThrow(() -> new IllegalStateException("Module orders was not found"));

        ApplicationModule inventory = modules.getModuleByType(InventoryService.class)
                .orElseThrow(() -> new IllegalStateException("InventoryService has no module"));

        assertThat(orders.getBasePackage().getName())
                .isEqualTo("com.acme.shop.orders");
        assertThat(inventory.getName()).isEqualTo("inventory");
    }
}
```

`getModuleByName(…)` returns an `Optional<ApplicationModule>` by logical name. `getModuleByType(…)` identifies the module containing a given Java type. If the result is empty, check the root package, module name, or the location of the passed class; do not infer module membership merely from folder names.

Other lookup APIs that can be helpful:

| API | Purpose |
|---|---|
| `modules.getModuleForPackage("com.acme.shop.orders")` | Find the module containing a package |
| `modules.getRootPackages()` | Retrieve the root packages of the model |
| `modules.getModuleByType(OrderService.class)` | Find the module containing a specific class |
| `modules.stream()` | Traverse modules to generate reports |

## 8. Observing the Module Model Is Not Architecture Verification

Printing the model lets you see the discovered structure. It does not automatically assert that all dependencies are valid. After inspecting it, you can call `verify()` to run the built-in architectural rules:

```java
@Test
void verifiesTheDiscoveredModuleModel() {
    ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

    modules.forEach(System.out::println);
    modules.verify();
}
```

If the module model discovers the expected modules but `verify()` fails, read the violation to identify dependency cycles, internal package accesses, or disallowed dependencies. If the module list itself is wrong from the start, review the application class passed in and the package structure before adjusting dependency rules.

In practice, you can separate these two responsibilities into two distinct tests: one test that prints or checks the module list for diagnostics, and an architecture test calling `verify()` as a quality gate in CI. There is no need to print the full model on every production run if the application has no diagnostic need for it.

## 9. Step-by-Step Walkthrough

Follow these steps on the sample application:

1. Verify that `ShopApplication` resides in the `com.acme.shop` package.
2. Verify that `orders`, `inventory`, and `customers` are direct subpackages.
3. Add `spring-modulith-starter-core` if the project does not yet have the module model on the compile classpath.
4. Create the `ModuleModelTests` test in package `com.acme.shop`.
5. Initialize the model with `ApplicationModules.of(ShopApplication.class)`.
6. Print all modules with `modules.forEach(System.out::println)`.
7. Read the logical name, base package, Spring beans, and visibility in the output.
8. Print a concise list using `stream()` and sort by module name.
9. Look up `orders` with `getModuleByName("orders")` and look up `InventoryService` with `getModuleByType(InventoryService.class)`.
10. Call `modules.verify()` in an architecture test to check module rules.

## 10. Expected Results and Handling Discrepancies

After this exercise, you should have a module model with the three expected modules. Results can be recorded in a table:

| Module | Expected base package | Example Spring bean |
|---|---|---|
| `orders` | `com.acme.shop.orders` | `OrderService` |
| `inventory` | `com.acme.shop.inventory` | `InventoryService` |
| `customers` | `com.acme.shop.customers` | `CustomerService` |

If a module is missing:

- Check the package of `ShopApplication` and the class passed to `ApplicationModules.of(…)`.
- Check whether the module package sits beneath the root package.
- Check whether the module has packages or metadata causing the detection strategy to behave differently.

If a module contains too many classes:

- Identify which base package is being recognized.
- Check whether subpackages truly belong to the same module or should become standalone modules.
- Only use a custom detection strategy or nested modules when the business structure requires it.

If the output contains an unexpected bean:

- Identify the package declaring the bean.
- Check component scanning and the class's location.
- Consider whether the bean belongs in another module or a shared configuration package.

Do not reorganize packages or tweak the detection strategy just to make the output match the example. The model must reflect the real structure and business boundaries of the application.

## 11. Extension Exercises

Once you can print the module model, try the following changes in a separate working branch:

**Exercise 1 — Add a new module.** Create a `shipping` package and a `ShippingService` Spring bean. Re-run the test and confirm the new module appears in the output.

**Exercise 2 — Expose a Named Interface.** Create an `orders.api` package, annotate it with `@NamedInterface("api")`, move a shared contract into this package, and print the module model again. Observe the API visibility compared to the `orders.internal` package.

**Exercise 3 — Look up by type.** Use `getModuleByType(ShippingService.class)` to confirm the new class belongs to the `shipping` module.

**Exercise 4 — Add an architecture gate.** Call `verify()` and observe the result. If there is a violation, determine whether it stems from module discovery or a dependency rule before fixing it.

**Exercise 5 — Compare outputs.** Save the output before and after adding a module or Named Interface to precisely describe how the module model changed.

## 12. Self-Check Questions

| Question | Expected answer |
|---|---|
| What does `ApplicationModules.of(ShopApplication.class)` produce? | An in-memory representation of the application module arrangement discovered from the codebase. |
| Why is it important to pass the right application class? | The class's package serves as the starting point for package-based module detection. |
| What does `modules.forEach(System.out::println)` print? | A representation of each module, including its logical name, base package, and discovered component details. |
| Does `ApplicationModules` start a Spring ApplicationContext? | No. It analyzes the codebase to construct the module model. |
| Does printing the model replace `verify()`? | No. Printing the model is for observation; `verify()` runs architectural rules. |
| What type does `getModuleByName(…)` return? | `Optional<ApplicationModule>`. |

Upon completion, you should be able to initialize `ApplicationModules` on your own, print the module arrangement, read the output, and explain the difference between observing the model and verifying architecture.

## References

- [Spring Modulith — Fundamentals: The ApplicationModules Type](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
