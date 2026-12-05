# ApplicationModules Is the Overall Model of Modules

In a Spring Boot application organized as a modular monolith, you need to view all modules as a structured system: which modules exist, which packages each module owns, which parts of the API are exposed, and how the modules relate to one another. Spring Modulith provides the **ApplicationModules** class to represent that overall view in memory.

You can think of ApplicationModules as an application-level model. It is created by analyzing the source code structure and module configuration, and it then holds **ApplicationModule** objects representing each recognized module. Thanks to this overall model, you can list, look up, and verify modules through a unified API.

This is the core point of this topic: ApplicationModules describes the entire way the application is divided into modules; ApplicationModule describes a specific module within that division.

## 1. Distinguishing ApplicationModules and ApplicationModule

The two names look similar, but they represent two different levels:

| Type | Role | Scope |
|---|---|---|
| ApplicationModules | Aggregate model of the application's modules | Entire application |
| ApplicationModule | Model of a specific module | Single module |
| @ApplicationModule | Annotation declaring metadata or rules for a module package | Configuration of one module |

ApplicationModules is not merely a list of package names. It is the central entry point for working with the module model: creating the model, iterating over modules, finding modules by name or Java type, and running architectural verification.

Each ApplicationModule describes a recognized functional unit in the application. Depending on structure and configuration, its information can include the base package, module identifier, exposed named interfaces, internal types, Spring beans, published or listened events, and direct or transitive dependencies.

The diagram below illustrates the relationship between the two levels:

~~~mermaid
flowchart TD
    A["Application class ShopApplication"] --> B["ApplicationModules"]
    B --> C["ApplicationModule: catalog"]
    B --> D["ApplicationModule: orders"]
    B --> E["ApplicationModule: customers"]
    C --> F["Packages, API, beans, and dependencies of catalog"]
    D --> G["Packages, API, beans, and dependencies of orders"]
    E --> H["Packages, API, beans, and dependencies of customers"]
~~~

When reading Spring Modulith code or APIs, keep this distinction clear. ApplicationModules manages the application-wide view; ApplicationModule is the element describing each individual module within that view.

## 2. Creating the Overall Model from the Application Class

The common starting point is calling the static method of() with the Spring Boot bootstrap class:

~~~java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        org.springframework.boot.SpringApplication.run(
            ShopApplication.class, args
        );
    }
}
~~~

You create the module model from this class:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

ApplicationModules.of() takes the class as a reference point to determine the application scope to analyze. By default structure, the package containing the application class is the base package; its direct sub-packages are treated as module packages.

Example:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── CatalogManagement.java
│   └── internal
│       └── CatalogRepository.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
└── customers
    ├── CustomerManagement.java
    └── internal
        └── CustomerRepository.java
~~~

With this layout, Spring Modulith can recognize the catalog, orders, and customers modules. Each module's sub-packages and exposure rules are further analyzed to determine the API part and the internal part.

You can also create the model from a package name:

~~~java
ApplicationModules modules = ApplicationModules.of("com.acme.shop");
~~~

Using the application class is usually easier to maintain because the starting point is tied to the actual bootstrap class. Using a package name is useful when you want to specify the base package directly.

Module detection is based on packages and architectural metadata, not on the framework inferring business meaning from names. If an application is organized differently from the default conventions, Spring Modulith provides mechanisms to customize module detection and the base package. The development team needs to configure them explicitly so the model accurately reflects the chosen boundaries.

## 3. What Information Does the Created Model Contain?

After calling of(), you have an ApplicationModules object in memory. This object gathers the ApplicationModule instances detected from the codebase and their corresponding configuration.

The information in the model can be grouped into four aspects:

| Aspect | Described Content | Design Significance |
|---|---|---|
| Identity and location | Module name or identifier, base package | Identifies which code area the module belongs to |
| Components | Java types, Spring beans, and related components | Understands what the module consists of |
| Interface surface | Default API package, named interfaces, and internal parts | Determines what other modules are allowed to use |
| Relationships | Inter-module dependencies, published or listened events | Understands how modules connect to one another |

For example, the orders module may have the base package com.acme.shop.orders, expose OrderManagement as its business API, contain OrderRepository in the internal package, and depend on the catalog API.

ApplicationModules maintains the overall view so that module-level information can be queried and verified within the same model. It does not replace the source code or store an independent deployment copy of the modules. It is an architectural analysis result built in memory.

## 4. Iterating Over and Inspecting All Modules

ApplicationModules implements the Iterable<ApplicationModule> interface and also provides a stream() method. Therefore, you can iterate through modules in several familiar Java ways.

~~~java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

// Iterate over each module
modules.forEach(System.out::println);

// Or use the Stream API
long moduleCount = modules.stream().count();

System.out.println("Module count: " + moduleCount);
~~~

When printing each ApplicationModule, the module's text representation lets you inspect its logical name, base package, Spring beans, and accessibility information. This is a quick way to check how Spring Modulith is recognizing the application.

You can visualize the inspection flow as follows:

~~~mermaid
flowchart LR
    A["ApplicationModules"] --> B["Iterable"]
    A --> C["stream()"]
    B --> D["ApplicationModule"]
    C --> D
    D --> E["Inspect each module"]
~~~

Iterating over the model is useful in situations such as:

- Checking how many modules the application has been recognized as.
- Viewing the base package of each module.
- Comparing the actual structure against the agreed architecture diagram.
- Detecting modules that were not recognized due to misplaced packages or an unsuitable detection configuration.

If the printed output does not match the expected architecture, check the class or package passed to of(), the application's base package, and the module detection strategy.

## 5. Looking Up Modules from the Overall Model

Besides iterating over all modules, ApplicationModules also allows finding a specific ApplicationModule.

**Find by module name**

~~~java
modules.getModuleByName("orders")
    .ifPresent(System.out::println);
~~~

The getModuleByName() method returns an Optional<ApplicationModule>. Because the module may not exist in the model, calling code should handle the empty Optional case rather than assuming a result will always be found.

**Find by Java type**

~~~java
modules.getModuleByType(OrderManagement.class)
    .ifPresent(System.out::println);
~~~

This approach is suitable when you know a specific class and want to determine which module it belongs to. For example, given OrderManagement.class, the model can find the module containing that class.

**Find by package**

~~~java
modules.getModuleForPackage("com.acme.shop.orders")
    .ifPresent(System.out::println);
~~~

This approach is useful when the input is a package name rather than a class or module name.

Lookup methods can be used in developer tooling, architectural tests, or code that needs to analyze part of the model. Choose the lookup key based on the data you have: the logical name when the module name is known, the Java type when working with a class, and the package when working with package structure.

## 6. Verifying the Entire Model with verify()

One of the greatest values of ApplicationModules is the ability to verify architecture at the application level. After creating the model, you can call verify():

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

This call instructs Spring Modulith to check the module structure rules applied across the entire model. Key checks include:

1. **No dependency cycles between modules.** Module-level dependencies must form a directed acyclic graph.
2. **Access only exposed APIs of other modules.** References from one module to types located in another module's internal package are detected as violations according to the corresponding rules.
3. **Adhere to the declared list of allowed dependencies.** When a module configures allowedDependencies, actual dependencies must comply with that policy.

If violations are detected, verify() throws an exception so the test fails. The team can include this test in CI so every change is checked against the defined module boundaries.

If you need to handle the list of violations more flexibly, ApplicationModules also provides detectViolations(). This method returns a Violations object so the team can inspect, filter, or throw errors when violations remain. Unlike verify(), detectViolations() always performs the check when called.

Keep in mind that verify() checks the architecture modeled from code and configuration. It does not prove business logic correctness, does not test every runtime flow, and does not replace unit or integration tests. It adds a dedicated verification layer for module structure.

## 7. The Overall Model in a Workflow

Suppose the team is developing a sales application. The team agrees on three main modules: catalog, orders, and customers. The orders module needs to use the APIs of catalog and customers; the remaining modules must not depend back on orders.

ApplicationModules can be applied following this workflow:

~~~mermaid
flowchart TD
    A["Select ShopApplication class"] --> B["ApplicationModules.of(...)"]
    B --> C["Analyze packages and metadata"]
    C --> D["Create ApplicationModules model"]
    D --> E["Iterate and look up ApplicationModule"]
    E --> F["Compare boundaries and dependencies"]
    F --> G["verify()"]
    G --> H["Valid architecture"]
    G --> I["Report errors for team to resolve"]
~~~

In this workflow:

- of() sets the starting point and creates the overall model.
- Each ApplicationModule provides a detailed view of one module.
- forEach() or stream() helps inspect all modules.
- The getModuleByName(), getModuleByType(), and getModuleForPackage() methods help locate modules based on available input.
- verify() checks architectural rules across the overall model.

The team should build the model from the application class that matches the codebase and use the same starting point in architectural tests. That way, verification results stay consistent with the application scope the team defined.

## 8. Limitations to Understand Correctly

**ApplicationModules is not a Spring ApplicationContext.** ApplicationContext manages beans initialized during the application lifecycle. ApplicationModules describes the module structure inferred from the codebase and architectural metadata. The two objects serve different purposes.

**ApplicationModules is not a module loader.** It does not create separate classloaders, does not split modules into processes, and does not automatically isolate memory or transactions between modules. Modules still belong to a single unified Spring Boot application.

**The model does not update automatically when source code changes.** The object is created from the analysis result at the time of() is called. When you need to reflect changes in the codebase, recreate the model in the next check.

**Module detection depends on structure and configuration.** Misplaced packages or an unsuitable detection strategy can cause the model to differ from the team's intent. Spring Modulith provides customization mechanisms, but the team must explicitly declare the desired organization.

**ApplicationModule and the @ApplicationModule annotation are different.** ApplicationModule is a model object in the Spring Modulith API; the @ApplicationModule annotation is a way to declare metadata on an appropriate package or type. Do not confuse the analyzed object with the annotation used for configuration.

## Conclusion

ApplicationModules is the in-memory aggregate model describing how a Spring Boot application is divided into application modules. It is created from an application class or base package, contains ApplicationModule instances, and provides an API to iterate, look up, inspect, and verify the entire structure.

By using ApplicationModules, the team has a unified entry point to read the architecture from the codebase and turn modular monolith rules into automatable checks. ApplicationModule tells you what each module is; ApplicationModules tells you how all the modules combine into the application architecture.
