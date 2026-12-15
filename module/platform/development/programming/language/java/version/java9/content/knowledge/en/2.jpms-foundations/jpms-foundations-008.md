# Choosing Module Boundaries by Responsibility and Public Contract

In JPMS, a well-designed module groups components serving a single responsibility, exposes the exact contract that other parts need to use, and keeps implementation details internal. This boundary determines which module owns which functionality, which parts other modules may depend on, and how far internal changes can propagate.

The goal is not to create as many modules as possible. The goal is to make the dependency structure reflect the system's architecture, so each part has a clear responsibility, maintainable APIs, and controlled change impact.

The scope of this lesson uses current JPMS and examples compilable with Java 17 or later. Modules in the examples run within the same JVM.

## Learning Objectives

After this lesson, you can:

- Determine reasonable responsibilities and boundaries for each module.
- Distinguish public APIs from internal implementation packages and classes.
- Design dependency directions that avoid cycles and do not expose unnecessary details.
- Choose when to use an API module, an implementation module, or a service provider.
- Read module descriptors and understand how `requires`, `exports`, `uses`, and `provides` support boundaries.
- Evaluate module boundaries using criteria of cohesion, coupling, data ownership, and modifiability.

## 1. What Is a Module Boundary?

A module is a named unit that can declare dependencies and specify which packages are exposed. In JPMS, the module descriptor `module-info.java` describes those relationships.

A module boundary has two sides:

1. **Responsibility boundary:** the module is responsible for a meaningful group of functions. Components inside usually change together because they serve the same purpose.
2. **Access boundary:** the module exposes a contract sufficient for other modules; the rest is kept internal.

A module can contain multiple packages and many classes. Packages organize namespaces and access scopes in source code; modules add a higher-level boundary between groups of packages. Merely creating new directories or packages does not create a JPMS boundary.

### 1.1. Responsibilities Must Have Clear Business or Technical Meaning

For example, in a sales system, responsibilities might include:

- Catalog: managing product information and lookup capabilities.
- Ordering: receiving and managing orders.
- Billing: calculating totals and handling invoices.
- Identity: authentication and identity information.

These are distinct capabilities with different rules and reasons to change. They can be module candidates if their APIs and dependencies are sufficiently clear.

A module does not necessarily correspond to one screen, one controller, one database table, or one class. Those divisions typically reflect implementation details rather than stable responsibilities.

### 1.2. Cohesion and Coupling

Two concepts help evaluate boundaries:

- **Cohesion:** whether components within the same module closely relate to a single responsibility.
- **Coupling:** how many details of another module one module needs to know to accomplish its work.

Good boundaries generally have high internal cohesion and low external coupling. If a business change frequently forces multiple modules to be edited together, responsibilities may be poorly split or public contracts may be inappropriate.

For example, pricing calculation logic and discount policies usually belong to the same pricing capability. Placing them across multiple modules without clear contracts may force modules to directly access each other's internal data and rules.

### 1.3. Boundaries Based on Reasons to Change

Consider changes that frequently occur:

- Which rules usually change together?
- Which parts have an independent development lifecycle?
- Which parts need to be tested and released together?
- Which team is responsible for maintaining the contract?
- Which component can be swapped without forcing callers to change?

Classes that usually change together can belong to the same module. Parts with independent reasons to change can be candidates for separation, provided splitting does not introduce excessive communication and dependencies.

Do not decide based solely on lines of code or class count. A large module can still make sense if its responsibility is unified; a small module can still make no sense if it merely isolates one class without creating a valuable contract.

## 2. Designing the Public Contract

### 2.1. The Contract Is What the Module Commits to Provide

The public contract consists of the types, methods, and usage rules that the module allows outsiders to rely upon. In JPMS, a package must be exported before `public` types in that package can be accessed by other modules in the standard way.

A good contract should:

- Accurately represent the capability the module provides.
- Have easy-to-understand names and data types.
- Expose only operations that callers genuinely need.
- Not force callers to know internal storage or processing details.
- Remain maintainable when the module changes its implementation.
- Have clear error semantics and data meanings.

For example, a catalog module might expose `ProductCatalog` with an operation to search products. Callers need to know how to query and receive results; callers do not need to know whether data comes from memory, a database, or another service.

### 2.2. Exposing Appropriate Interfaces or API Types

Interfaces are useful when a module wants to define a contract that can have multiple implementations. Records or immutable classes are useful when passing data across boundaries.

Example:

~~~java
package com.acme.catalog.api;

import java.util.List;

public interface ProductCatalog {
    List<Product> findAll();

    String sourceName();
}
~~~

~~~java
package com.acme.catalog.api;

public record Product(String id, String name, int price) { }
~~~

Other modules depend on types in the API package. The interface implementation can change while callers keep the same usage as long as the contract does not change.

Not every API needs an interface. If there is only one stable way to implement it and no need for substitution or extension, a public class may be simpler. Creating an interface for every class bloats the contract and increases the number of types to maintain.

### 2.3. Keep Implementation Details in Unexported Packages

A module can contain an API package and multiple internal packages:

~~~text
catalog.module
├── com.acme.catalog.api       # exported
├── com.acme.catalog.internal  # internal
├── com.acme.catalog.storage   # internal
└── com.acme.catalog.mapping   # internal
~~~

Other modules can only access exported packages. The remaining packages can hold repositories, adapters, mappers, caches, algorithms, and private helpers.

Do not export every package just for calling convenience. Each exported package expands the API surface and can become a commitment the module must uphold. Add an export only when there is a clear external usage need.

### 2.4. Distinguish `exports` and `opens`

- `exports` allows other modules to access `public` types in the published package.
- `opens` allows deep reflective access into a package under JPMS rules; it does not replace a normal API contract.

Open a package only when there is a specific reflection need, such as a component needing to read or instantiate objects via reflection. If a package needs to be opened for a specific module, use qualified `opens` rather than opening to all. Do not use `opens` as a substitute for public API design.

### 2.5. Avoid Leaking Internal Details in the API

An API becomes hard to change if its return types or parameters depend directly on internal implementation. For example, if the catalog module returns an `InternalDatabaseRow` class, every calling module becomes bound to the database structure.

Use types belonging to the public contract such as `Product`, `ProductSummary`, or domain interfaces. Do not expose connections, internal entities, cache classes, or implementation-library-specific types if callers do not genuinely need them.

Also avoid creating a `common` or `shared` module containing every shared type. An overly large shared module easily becomes a dependency hub and couples every module together. Put into shared APIs only types with stable meaning that genuinely belong to the contract between parties.

## 3. Designing Dependency Direction

### 3.1. Consuming Modules Depend on the Contract

A common design direction is:

~~~text
Application / orchestrating module
          |
          v
       API module
          ^
          |
Implementation module
~~~

The implementation module depends on the API to fulfill the contract. The consuming module also depends on the API. As a result, the consuming module does not need to depend on concrete implementation classes.

This is a way to apply the principle of depending on abstractions. JPMS does not automatically design the right graph for you; module descriptors merely declare and help the JVM/compiler enforce the chosen relationships.

### 3.2. Avoid Circular Dependencies

If A needs B and B in turn needs A, the two modules are tightly coupled. Compiling, testing, and changing each module independently become difficult; responsibilities may not have been split properly.

When spotting a circular dependency:

1. Identify the contract that is genuinely shared.
2. Place that contract into an API module with a clear responsibility.
3. Have modules that need it depend on the API.
4. Move orchestration up to a higher-level module if the relationship between the two sides is a workflow.
5. If the two parts always change and release together, consider keeping them in the same module.

Do not create an empty API module merely to break a dependency cycle. A new module must have a meaningful contract and a reason to exist.

### 3.3. Limit Upward Dependencies from Low Layers to High Layers

For example, a storage module should not depend on an app module just to invoke a callback or fetch configuration. Define the contract that storage needs and place it in an appropriate position in the architectural graph.

If a low-level module knows too much about the application, it is hard to reuse and hard to test independently. High-level modules should orchestrate capabilities, while capability-providing modules hold the rules and data belonging to their responsibility.

### 3.4. Do Not Create Split Packages

A split package occurs when the same package name appears in multiple modules. This is a source of ambiguity and conflicts when using the module path. Each package should have a single clear owner.

When splitting an existing package into modules, determine which module owns that package and move related classes together. Do not divide one package across multiple modules and expect JPMS to merge them.

### 3.5. Use `requires transitive` Intentionally

Normally, `requires` declares a direct dependency of a module. `requires transitive` additionally lets modules depending on this module read a propagated dependency.

Use `requires transitive` only when a type in the module's public API forces consumers to also read that dependency module. If the dependency is used only in internal implementation, `requires` is enough. Using `transitive` arbitrarily leaks dependencies and enlarges the graph consumers must carry.

## 4. When Should API and Implementation Be Separate Modules?

Separating API and implementation into distinct modules is helpful when:

- Multiple applications need to share a single contract.
- Multiple valid implementations exist, such as in-memory, file, or remote.
- You want consumers not to depend on implementation packages.
- Providers need to be swapped by environment or configuration.
- The API needs to remain more stable than the rate of change of implementations.

There is no need to split if the API and implementation are always used together, have no independent consumers, and splitting only creates extra empty modules. You can keep the API package and internal packages in the same module; JPMS still controls which packages are exported.

### 4.1. `ServiceLoader` for Extension Points

When a consuming module only needs a contract and does not need to know concrete implementation classes, `ServiceLoader` can be used:

- The API module declares the service interface.
- The implementation module supplies the implementation.
- The application module declares `uses`.
- The provider module declares `provides ... with ...`.

This approach removes direct compile-time dependencies from the application to implementation classes. It is useful for internal plugins, adapters, or multiple providers. If there is only one fixed implementation and substitutability is not needed, calling the API directly may be simpler.

## 5. Runnable Example: Separating Catalog Contract from Implementation

The example comprises three modules:

- `catalog.api`: owns the `ProductCatalog` contract and `Product` data type.
- `catalog.memory`: implements the contract with in-memory data; implementation package is not exported.
- `catalog.app`: uses the contract via `ServiceLoader`, without importing implementation classes.

Directory structure:

~~~text
src/
├── catalog.api/
│   ├── module-info.java
│   └── com/acme/catalog/api/
│       ├── Product.java
│       └── ProductCatalog.java
├── catalog.memory/
│   ├── module-info.java
│   └── com/acme/catalog/memory/
│       └── InMemoryProductCatalog.java
└── catalog.app/
    ├── module-info.java
    └── com/acme/catalog/app/
        └── Main.java
~~~

### 5.1. Module `catalog.api`

File `src/catalog.api/module-info.java`:

~~~java
module catalog.api {
    exports com.acme.catalog.api;
}
~~~

File `src/catalog.api/com/acme/catalog/api/Product.java`:

~~~java
package com.acme.catalog.api;

public record Product(String id, String name, int price) { }
~~~

File `src/catalog.api/com/acme/catalog/api/ProductCatalog.java`:

~~~java
package com.acme.catalog.api;

import java.util.List;

public interface ProductCatalog {
    List<Product> findAll();

    String sourceName();
}
~~~

This module exposes exactly one API package. Consumers know `Product` and `ProductCatalog`; they do not know where the data is stored.

### 5.2. Module `catalog.memory`

File `src/catalog.memory/module-info.java`:

~~~java
module catalog.memory {
    requires catalog.api;

    provides com.acme.catalog.api.ProductCatalog
            with com.acme.catalog.memory.InMemoryProductCatalog;
}
~~~

File `src/catalog.memory/com/acme/catalog/memory/InMemoryProductCatalog.java`:

~~~java
package com.acme.catalog.memory;

import com.acme.catalog.api.Product;
import com.acme.catalog.api.ProductCatalog;
import java.util.List;

public final class InMemoryProductCatalog implements ProductCatalog {
    public InMemoryProductCatalog() {
    }

    @Override
    public List<Product> findAll() {
        return List.of(
                new Product("P-100", "Keyboard", 120),
                new Product("P-200", "Mouse", 40)
        );
    }

    @Override
    public String sourceName() {
        return "in-memory";
    }
}
~~~

The implementation module declares `requires catalog.api` because it implements the contract. It declares the provider with `provides`. Package `com.acme.catalog.memory` is not exported, so the application cannot access the implementation in the ordinary way.

### 5.3. Module `catalog.app`

File `src/catalog.app/module-info.java`:

~~~java
module catalog.app {
    requires catalog.api;

    uses com.acme.catalog.api.ProductCatalog;
}
~~~

File `src/catalog.app/com/acme/catalog/app/Main.java`:

~~~java
package com.acme.catalog.app;

import com.acme.catalog.api.Product;
import com.acme.catalog.api.ProductCatalog;
import java.util.List;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        ProductCatalog catalog = ServiceLoader
                .load(ProductCatalog.class)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException("No ProductCatalog provider"));

        List<Product> products = catalog.findAll();

        System.out.println("catalog=" + catalog.sourceName());
        System.out.println("count=" + products.size());
        System.out.println("products="
                + products.stream().map(Product::name).toList());
    }
}
~~~

The application depends only on the API. It does not import or instantiate `InMemoryProductCatalog`. The provider is discovered through the service contract.

### 5.4. Compiling and Running with Java 17+

From the directory containing `src`, run:

~~~bash
javac --release 17 --module-source-path src -d out -m catalog.api,catalog.memory,catalog.app
java --module-path out -m catalog.app/com.acme.catalog.app.Main
~~~

Stdout output:

~~~text
catalog=in-memory
count=2
products=[Keyboard, Mouse]
~~~

The example demonstrates:

1. The API contract has its own module and exports only the necessary package.
2. The implementation module depends on the API, whereas the application does not depend on the implementation package.
3. The application requests the service contract; the provider registers the implementation via its module descriptor.
4. The provider can be replaced with another module implementing the same contract without modifying calling code, provided behavior and contract remain compatible.

If an application has only one fixed implementation and does not need a provider mechanism, it can be simplified by placing the API and implementation in the same module or invoking the implementation via an exported factory. Choose the level of separation suited to real needs.

## 6. Process for Choosing Module Boundaries in a Project

### Step 1: List Capabilities and Responsibilities

Write down the use cases, business rules, and main components. Group components serving the same capability; mark parts that are merely shared technical utilities.

Do not start by creating a module for every existing package. The package structure may reflect development history rather than good boundaries.

### Step 2: Identify Ownership

For each functional group, identify:

- Who owns the rules and data?
- Who is allowed to mutate state?
- Which operations do other modules need to call?
- Which components are purely implementation details?
- Which parts can change independently?

A module should have clear ownership of its responsibility. If multiple modules directly mutate the same state or maintain duplicate copies of rules, revisit the boundary.

### Step 3: Write the Contract Before Publishing Packages

Determine the data types, interfaces, and operations that outsiders genuinely need. Check whether the API exposes implementation classes, database types, or unnecessary dependencies.

Review the contract from the consumer's perspective: which use cases do they need to complete, what data do they need, and how should they handle errors? Do not expose a method merely because the implementation class happens to have it.

### Step 4: Sketch the Dependency Graph

Sketch which module needs which module's API. Dependency direction should be easy to explain, acyclic, and free of unnecessarily pulling implementation dependencies up to the application module.

Check for these cases:
- A module uses only one API type but has to depend on an entire implementation module.
- A low-level module has to know about the application module.
- Many modules depend on an oversized `common` module.
- The same package appears in multiple modules.
- A public API exposes a dependency that requires `requires transitive`, yet the descriptor does not declare it properly.

### Step 5: Keep Packages Internal and Limit Exports

Move implementation classes into internal packages. Export only contract packages. Open packages for reflection only when there is a specific requirement and the authorized modules can be identified.

### Step 6: Validate with Real Changes

Try swapping an implementation without editing the calling module. Try adding a new provider module if the architecture needs extensibility. Verify that internal changes do not force consumers to access internal packages.

A boundary is meaningful only when it reduces coupling during real changes, not merely when it makes module descriptors look neat.

### Step 7: Incorporate Rules into Code Reviews

When reviewing changes, check:

- Is a module taking on unrelated responsibilities?
- Does the API expose internal types?
- Do new dependencies follow the right direction?
- Are there circular dependencies or split packages?
- Can the change be kept inside the module?
- Do module, package, and API names accurately express their responsibilities?

## 7. Signs That Boundaries Are Poorly Chosen

| Sign | Potential Issue | Remediation |
|---|---|---|
| Every small change requires editing multiple modules | Responsibilities are fragmented or the API is unsuitable | Merge parts that frequently change together or redesign the contract |
| A module exports nearly every package | Leaked implementation details | Keep packages internal and shrink the API |
| The application module imports concrete implementation classes | Coupling to implementation | Depend on the API or use a service provider when appropriate |
| Circular dependencies exist | Direction of responsibility is unclear | Extract a meaningful contract or place orchestration at the right layer |
| A `common` module contains many business rules | Ownership is blurred | Move rules back to the business module that owns them |
| A module has only one class and no useful boundary | Overly fine-grained split | Consider merging into a module with the same responsibility |
| Multiple modules mutate the same state | Data ownership is unclear | Choose one module to own the mutation operation and expose an API |

## 8. Self-Assessment Checklist

- [ ] Can explain how a responsibility boundary differs from a package boundary.
- [ ] Can evaluate cohesion and coupling when deciding to split modules.
- [ ] Can identify components that frequently change together.
- [ ] Can articulate the public contract and why it must stay small.
- [ ] Distinguish `exports` from `opens`.
- [ ] Know why implementation packages should not be exported.
- [ ] Can design dependency direction from consuming module to API.
- [ ] Can spot circular dependencies and split packages.
- [ ] Know when to separate API and implementation.
- [ ] Can read the `uses` and `provides` example with `ServiceLoader`.
- [ ] Know how to validate boundaries by swapping an implementation without modifying callers.
- [ ] Do not create modules merely to increase module count or mechanically mirror directory structure.
