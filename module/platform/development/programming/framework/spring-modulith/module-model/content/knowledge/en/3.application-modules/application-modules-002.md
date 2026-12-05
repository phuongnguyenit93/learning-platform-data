# Initializing with ApplicationModules.of(Application.class)

In Spring Modulith, `ApplicationModules` is the object representing the module model of a Spring Boot application. You initialize the model by passing the application class as an anchor point:

```java
ApplicationModules modules = ApplicationModules.of(Application.class);
```

This call tells Spring Modulith where to start analyzing the package structure to recognize business modules and the dependency relationships between them. `Application.class` is the syntax for obtaining the `Class` object of the application class; in a real project, the class name might be `ShopApplication.class`, `OrderServiceApplication.class`, or another name chosen by the team.

For the `SPRING_MODULITH_MODULE_MODEL` module, understanding this initialization point correctly is the first step toward using `ApplicationModules` for subsequent tasks such as verifying module boundaries, inspecting the dependency model, and generating architecture documentation.

## 1. What Is ApplicationModules?

`ApplicationModules` belongs to the `org.springframework.modulith.core` package. It describes the application modules detected by Spring Modulith in the application, along with related architectural information such as the packages belonging to a module, the types used by other modules, and the dependency relationships between modules.

For example, an e-commerce application might be organized as follows:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── customer
    ├── CustomerManagement.java
    └── internal
        └── CustomerRepository.java
```

With the default structure, `order`, `inventory`, and `customer` are application modules because they are direct sub-packages of the application's base package. Packages nested inside each module, such as `order.internal`, belong to the `order` module's scope; they do not automatically become separate top-level modules.

The model helps answer questions such as:

- Which business modules exist in the application?
- Which packages does each module own?
- Which module depends on which module?
- Is a consuming module using the public API or accessing the internal implementation of another module?

## 2. Choosing the Application Class as the Anchor Point

The parameter of `ApplicationModules.of(...)` is a `Class<?>` object. In most Spring Boot applications, you pass the class annotated with `@SpringBootApplication`, because this class usually resides in the base package enclosing the business modules.

Example:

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

The `ShopApplication` class resides in `com.acme.shop`. The `order`, `inventory`, and `customer` modules reside beneath this package. When creating the model, you pass that exact class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

The name `Application.class` in the general expression is only an example class name. If your project's bootstrap class is `ShopApplication`, use `ShopApplication.class`. Java passes a class reference at compile time; this is neither a class name string nor an application instance.

### Why Does the Application Class Package Location Matter?

Spring Modulith uses the package of the passed class as the base package for detecting the module structure. Therefore, you should place the application class in the common base package of the modules.

Appropriate example:

```text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
└── customer
```

If the application class is placed too deep:

```text
com.acme.shop
├── order
├── inventory
└── bootstrap
    └── ShopApplication.java
```

then the base package derived from `ShopApplication` will be `com.acme.shop.bootstrap`. The `order` and `inventory` packages lie outside that branch, so the model may fail to detect the modules the team expects. When encountering this situation, check the declared package of the application class and the actual package structure.

## 3. Initializing the Model in Code

To create the model, import `ApplicationModules` and call the static factory method `of` with the application class:

```java
import org.springframework.modulith.core.ApplicationModules;

public class ModuleModelExample {

    public ApplicationModules createModel() {
        return ApplicationModules.of(ShopApplication.class);
    }
}
```

The `of` method returns an `ApplicationModules` object. You can store this object in a variable to use for multiple subsequent operations. For example, the same model can be passed into an architecture verification step or a documentation generation tool.

Note that `ApplicationModules.of(...)` builds the structural model from classes and packages on the classpath. It is not equivalent to `SpringApplication.run(...)`: this call does not start the application, does not open a web server, and does not create the entire Spring `ApplicationContext` just to recognize modules.

## 4. Creating the Model and Verifying Are Two Separate Operations

Creating the `ApplicationModules` object gives you the model to work with. To instruct Spring Modulith to check architectural rules, you need to call `verify()`:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.verify();
```

`verify()` checks the dependency structure against the module rules recognized by Spring Modulith, including issues such as dependency cycles or access to internal parts of another module. If there are violations, the verification operation reports an error for the development team to address.

You can put this check into JUnit so it runs automatically with the test suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleVerificationTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Placing the test in the test source set helps CI detect changes that break module boundaries right during integration. If you only call `of(...)` without calling `verify()` or another operation that uses the model, you have only created the model; you have not yet requested architectural verification.

## 5. Conditions for Proper Initialization

When `ApplicationModules.of(...)` does not produce the expected model, check the following conditions one by one:

| Condition | What to Check | Consequence If Misconfigured |
|---|---|---|
| Correct application class | Pass the actual application class, usually the one with `@SpringBootApplication` | Analysis starts from the wrong base package |
| Correct base package | The application class resides in the common parent package of the modules | Some modules may fall outside the detection scope |
| Clear package structure | By default, modules reside in direct sub-packages of the base package | Packages may be grouped or recognized differently than expected |
| Appropriate dependency | The `spring-modulith-core` module is on the compile/test classpath and its version is managed consistently with the Spring Modulith version in use | Imports fail to compile or APIs cannot be called |
| Classes on the classpath | Application classes are compiled and present on the runtime classpath of the analysis step | The model cannot fully reflect the source code structure |

In Maven, the core dependency is typically declared as follows when the project already manages the Spring Modulith version via a BOM:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-core</artifactId>
</dependency>
```

If the project already uses an appropriate Spring Modulith starter, the core dependency may already be pulled in transitively. Check your project's dependency tree before adding a duplicate declaration. You should not mix different Spring Modulith versions across library modules.

## 6. Complete Example: Creating the Model for the Shop Application

Suppose the application structure is:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
└── inventory
    ├── InventoryManagement.java
    └── internal
        └── StockRepository.java
```

You can create the model and verify it in a test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ShopModuleTests {

    @Test
    void createsAndVerifiesModuleModel() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

When the test runs, Spring Modulith uses `ShopApplication.class` as the anchor point, analyzes the packages beneath `com.acme.shop`, builds the module model, and executes verification. If the dependency relationships comply with the rules, the test completes successfully. If a module illegally accesses an internal part or creates an invalid dependency relationship, the test fails and provides information for investigation.

From here, the same `modules` object can also be used in subsequent steps of the architectural workflow, such as passing it to `Documenter` to generate diagrams. Reusing the same model ensures subsequent operations rely on the same starting point and the same module recognition.

## 7. Common Misconceptions

**Confusing `Application.class` with a mandatory fixed name.** `Application` is just an illustrative name. Pass the class literal of the actual application class, such as `ShopApplication.class`.

**Passing a configuration class nested deep inside a module.** The passed class determines the base package for analysis. If the class sits deep under a module's package, sibling modules may be left out of scope. Choose the application class in the common base package.

**Assuming calling `of()` means the application has started.** `of()` creates the module model. Launching Spring Boot and creating the application context is a separate process.

**Assuming creating the model automatically fails CI on every violation.** Call `verify()` in a test or architectural check step to enforce rule verification.

**Assuming every sub-package is a top-level module.** Under the default detection strategy, direct sub-packages of the base package are modules; deeper packages usually belong to their parent module.

## Conclusion

`ApplicationModules.of(Application.class)` is the starting point for Spring Modulith to build the module model from the application's package structure. The argument should be the actual application class, typically located in the common base package of the modules. Once you have the `ApplicationModules` object, you can use it to verify the architecture with `verify()` and as input to other tools. Placing the application class properly and understanding the boundary between model creation and verification helps the team use Spring Modulith consistently in the test suite and CI.
