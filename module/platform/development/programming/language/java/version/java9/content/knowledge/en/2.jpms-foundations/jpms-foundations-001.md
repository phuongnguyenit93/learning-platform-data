# Motivation for Splitting a System into Modules with Clear Boundaries

The Java Platform Module System (JPMS), introduced in Java 9, provides a mechanism to divide a Java application or library into named modules with declared dependencies and controlled access scopes. The core motivation is to make the system's structure explicit in code and at runtime: which component provides functionality, which component is allowed to depend on it, and which implementation parts need to remain encapsulated.

JPMS remains the current foundation of Java. Small applications can continue to run on the classpath; using module descriptors is most valuable when a system has many packages, multiple functional groups, or requires a stable API contract between parts.

## Learning Objectives

After this lesson, you can:

- Explain the difficulties that arise when a system grows without clear boundaries between packages and dependencies.
- State the architectural goals of JPMS: explicit dependencies, strong encapsulation, reliable configuration, and maintainability.
- Distinguish the benefits of modules from merely splitting code into packages or directories.
- Identify cases where modularization is and is not yet appropriate.
- Read a three-module example that can be compiled and run with Java 17 or later.

## 1. Why Does a System Need Module Boundaries?

### 1.1. When an Application Is Still Small

An initial program may consist of only a few classes. Classes call each other directly, dependencies are few, and developers can easily grasp the entire structure. As the system grows, features such as user management, orders, payments, reporting, and external integrations can expand into many packages and groups of classes.

If every component can arbitrarily depend on every other component, a small change can ripple across many places. A class in the UI layer might call directly into storage details; a business module might use an internal class of another module; new dependencies might appear without being clearly reflected in the architecture. At that point, the directory structure may look subdivided, but the actual boundaries remain loose.

### 1.2. Problems When Boundaries Are Missing

- **Implicit dependencies:** Looking at a class makes it hard to tell which components it needs. Dependencies can be pulled in via the classpath or through other libraries.
- **Leaked implementation details:** A class declared `public` can be used by another component even though it was only created for internal use.
- **Cascading changes:** Modifying one implementation part may force many unrelated parts to change as well.
- **Hard-to-understand architecture:** Package names or directory layouts are not enough for the compiler to know which packages may be accessed from which components.
- **Hard-to-control dependencies:** Library versions, transitive dependencies, and unused components can make configuration increasingly complex.
- **Hard to divide work across teams:** If contracts between parts are unclear, teams easily depend on each other's internal classes and run into conflicts when making changes.

The classpath is still necessary and still supported in modern Java, but the traditional classpath does not fully self-describe access boundaries between groups of packages. JPMS adds a structural layer at the module level to address this problem.

## 2. Key Motivations for JPMS

### 2.1. Explicit Dependency Declarations

Each named module can declare the modules it needs through a module descriptor. Readers and build tools can determine which module reads which module. This makes dependencies part of the design, rather than just an indirect result of the classpath.

When a required dependency is missing or cannot be resolved, the module system can detect the problem during compilation or startup. As a result, configuration errors are caught earlier than waiting for a rarely executed call path to expose an error at runtime.

### 2.2. Strong Encapsulation, Limiting the Public API

In Java, the `public` keyword only states that a type or member can be accessed according to language rules. With a named module, a package must also be exported by the module before other modules can access the public API in that package.

This allows a module to expose a small API surface while keeping implementation packages internal. Internal classes can be renamed, split, or reorganized with minimal impact on consumers, as long as the public contract stays stable.

Strong encapsulation also reduces the chance that external components accidentally rely on implementation details. For reflective access, a module can separately control which packages are opened for that purpose; opening a package should be considered based on actual need.

### 2.3. Reliable Configuration and Clear Module Graphs

A modular system forms a dependency graph. JPMS and the JVM resolve this graph to determine the required modules and the readability relationships among them. The module descriptor states which dependencies are intentional for the module.

A clear graph helps:

- Detect required modules that are missing from the runtime configuration.
- Understand which component needs which module.
- Avoid arbitrary dependencies on internal packages.
- Support build tools, verification, and packaging a runtime with the required set of modules.

This is part of the goal of reliable configuration: components are loaded according to declared dependency structures, rather than relying on a large, hard-to-control classpath.

### 2.4. Reducing the Impact of Changes

When boundaries are well designed, a module provides a stable contract and keeps its implementation internal. An internal change does not need to spread to other modules if the public API remains unchanged.

For example, a reporting module only needs to know how to call the data retrieval API. It does not need to know which internal collection structure the data module uses, how queries are executed, or how repository classes are organized. The data module can optimize its implementation without forcing the reporting module to change.

This does not mean every change is automatically isolated. If the public API changes, dependent modules still need to be updated. The benefit lies in limiting what can be depended upon and clarifying where changes can have an impact.

### 2.5. Supporting Team Development and Reuse

A module with a clear API and dependencies enables teams to work in parallel on different parts. The team providing the module is responsible for the contract; the team using the module only depends on the published API.

A library module can be reused by multiple applications if its contract is stable. Module boundaries help library users know which parts are supported to call and which parts are internal details that should not be depended upon.

### 2.6. Supporting Smaller Runtimes When Needed

JPMS also enables tools such as `jlink` to create a runtime image containing the set of modules needed by an application. This is a useful benefit when building distributions with controlled runtime components.

However, not every modular application needs to build a custom runtime image. This is a deployment option when size, runtime environment, or distributability requires it; the architectural benefits of module boundaries remain valuable independently of `jlink`.

## 3. What Does a Good Module Boundary Look Like?

### 3.1. Boundaries Based on Responsibilities and Contracts

Divide the system by capabilities or business domains that have relatively independent responsibilities, such as catalog, identity, billing, or reporting. Each module should have an easily explainable purpose and an API serving that purpose.

Do not create a module per class or per package just to increase the module count. Overly small modules increase the overhead of declarations, dependencies, and coordination without providing meaningful boundaries.

### 3.2. Keep the API Small, Keep Implementation Internal

A module should only expose the types that consumers actually need. Packages containing adapters, helpers, internal repositories, or implementation details should be kept private if there is no reason to expose them.

If every package is exported, the system still has module descriptors, but the encapsulation benefit drops significantly. The larger the public API, the more details become long-term compatibility commitments.

### 3.3. Dependencies Follow the Architectural Direction

For example, an application module can depend on a service module; a service module depends on an API or domain module. Avoid having low-level modules depend back on the application module. Circular dependencies make boundaries hard to understand and reduce the ability to change independently.

A useful test is to ask: "If the implementation of this module changes, which modules actually need to know?" If the answer is too many modules, the API may be too broad or responsibilities may not be separated properly.

### 3.4. Do Not Confuse Modules with Microservices

JPMS organizes code and access rights within Java's module ecosystem. Modules typically run in the same JVM process, can call each other directly, and share memory according to Java's rules.

Splitting into modules does not automatically create independent services over a network, give each its own database, enable independent deployment, or create process-level fault isolation. Microservices are a distributed architecture decision with separate communication, operations, and deployment. An application can be a modular monolith: a single deployment unit with clear internal modules.

## 4. Example: Splitting a Catalog Application into Three Modules

This example has three modules:

- `catalog.api`: provides the shared `Product` data type.
- `catalog.service`: contains the business logic to retrieve the product list and exposes `ProductService`.
- `catalog.app`: is the entry-point application, using the API and service.

Directory structure:

~~~text
src/
├── catalog.api/
│   ├── module-info.java
│   └── com/acme/catalog/api/Product.java
├── catalog.service/
│   ├── module-info.java
│   └── com/acme/catalog/service/ProductService.java
└── catalog.app/
    ├── module-info.java
    └── com/acme/catalog/app/Main.java
~~~

### 4.1. Module catalog.api

File `src/catalog.api/module-info.java`:

~~~java
module catalog.api {
    exports com.acme.catalog.api;
}
~~~

File `src/catalog.api/com/acme/catalog/api/Product.java`:

~~~java
package com.acme.catalog.api;

public record Product(String name, int price) { }
~~~

The API module only exposes the package containing `Product`. Other modules can use the `Product` type through this contract.

### 4.2. Module catalog.service

File `src/catalog.service/module-info.java`:

~~~java
module catalog.service {
    requires catalog.api;
    exports com.acme.catalog.service;
}
~~~

File `src/catalog.service/com/acme/catalog/service/ProductService.java`:

~~~java
package com.acme.catalog.service;

import com.acme.catalog.api.Product;
import java.util.List;

public final class ProductService {
    public List<Product> findAvailableProducts() {
        return List.of(
                new Product("Keyboard", 120),
                new Product("Mouse", 40)
        );
    }
}
~~~

The service explicitly declares its dependency on `catalog.api`. The service package is exported so the application can call `ProductService`. In a larger system, repository or adapter details could reside in unexported packages.

### 4.3. Module catalog.app

File `src/catalog.app/module-info.java`:

~~~java
module catalog.app {
    requires catalog.api;
    requires catalog.service;
}
~~~

File `src/catalog.app/com/acme/catalog/app/Main.java`:

~~~java
package com.acme.catalog.app;

import com.acme.catalog.api.Product;
import com.acme.catalog.service.ProductService;
import java.util.List;

public final class Main {
    public static void main(String[] args) {
        List<Product> products =
                new ProductService().findAvailableProducts();

        System.out.println("module boundary=app -> service -> api");
        System.out.println("product count=" + products.size());
        System.out.println("product names="
                + products.stream().map(Product::name).toList());
    }
}
~~~

### 4.4. Compiling and Running

From the directory containing the `src` directory, using JDK 17 or later:

~~~bash
javac --release 17 --module-source-path src -d out -m catalog.api,catalog.service,catalog.app
java --module-path out -m catalog.app/com.acme.catalog.app.Main
~~~

Stdout output:

~~~text
module boundary=app -> service -> api
product count=2
product names=[Keyboard, Mouse]
~~~

The example demonstrates three things:

1. Dependencies are declared in module descriptors rather than relying solely on placing JARs on the classpath.
2. `catalog.service` reads `catalog.api` because it has `requires`, and `catalog.app` reads the APIs exported by the two modules.
3. Each module can keep its own implementation packages. Consuming modules only see what is exported.

In this small example, the modules reside in the same application and the same runtime. Splitting into modules creates structural and access boundaries; it does not turn them into three independent services.

## 5. When Should and Shouldn't You Modularize?

### Consider JPMS When

- The application has many functional groups and dependencies are becoming hard to track.
- A library needs to expose a stable API while keeping internal packages private.
- Multiple teams develop together and need clear contracts between parts.
- You need to control which module is allowed to read which module.
- You need to package a runtime image with a defined set of modules.

### No Rush to Modularize When

- The application is small, with few packages and dependencies, and boundaries are already clear through a simple structure.
- Proposed modules would be too small or lack meaningful APIs.
- Packages do not yet have stable responsibilities and dependencies are still changing constantly.
- The project is not yet ready to handle library or framework compatibility issues when moving to the module path.

The classpath remains a valid choice in modern Java. You can continue using the classpath if the project does not yet need the guarantees of JPMS. When migration is needed, plan according to the actual dependencies of the application and libraries in use; do not add module descriptors just to make the project look more modern.

## 6. Common Architectural Mistakes

- **Splitting modules by class count:** A module is not a new way to name directories. Each module needs a meaningful responsibility and contract.
- **Exporting every package:** Exposes implementation details and makes refactoring harder.
- **Creating circular dependencies:** Blurs dependency direction and makes modules hard to evolve independently.
- **Dumping everything into one giant module:** Module descriptors exist, but they do not create real architectural boundaries.
- **Assuming modules are microservices:** Modules do not provide network communication, independent deployment, or process isolation.
- **Using modules as a substitute for good design:** JPMS helps enforce designed boundaries; it does not decide the right domain, responsibilities, or APIs on its own.
- **Migrating the entire system at once:** Migration can affect dependencies and frameworks. Inventory dependencies, define APIs, and migrate in verifiable increments.

## 7. Thought Process When Splitting a System

1. Identify the main capabilities or business domains and the responsibilities of each part.
2. Define the minimal API that other parts need to use.
3. List dependencies in the direction from consumer to provider.
4. Place implementation details into internal packages and export only the necessary packages.
5. Check for circular dependencies, unnecessary dependencies, and APIs being used unexpectedly.
6. Compile, run, and inspect the module graph in the project's real configuration.
7. Only add a new module when it creates an understandable and maintainable boundary.

## 8. Self-Assessment Checklist

- [ ] Can explain why a large classpath and implicit dependencies cause difficulties as a system grows.
- [ ] Can state the four goals: explicit dependencies, strong encapsulation, reliable configuration, and easier maintenance.
- [ ] Understand that `public` in Java does not automatically mean a package is accessible to other modules.
- [ ] Know that a named module only exports necessary packages.
- [ ] Distinguish modules inside a JVM from microservices running in independent processes.
- [ ] Know when a modular monolith is an appropriate choice.
- [ ] Can read the `app -> service -> api` graph in the example.
- [ ] Know to check dependencies and APIs before splitting modules.
- [ ] Do not modularize merely to increase the number of modules.
