# Internal Packages and Relationships Between Subpackages

In Java, packages help group related types, manage names, and define package-private access scope. In JPMS, a module can contain multiple packages: API packages are exposed to other modules, while internal packages keep implementation classes and helpers inside. Packages named like `com.acme.catalog.internal.validation` and `com.acme.catalog.internal` are two independent packages; subpackages by naming convention do not automatically inherit access privileges from their parent package.

Designing proper package boundaries makes code easier to navigate, reduces coupling between parts, and keeps implementation details out of the public API. This lesson focuses on internal packages, the relationship between packages and subpackages, Java access scopes, and how to organize them in a modern named module.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between packages, subpackages, and modules.
- Accurately explain package-private scope and why a subpackage is not considered the same package.
- Distinguish an internal package from a package-private type or member.
- Understand the relationship between unexported packages and exported packages within the same module.
- Organize API, internal, validation, storage, and mapping packages by responsibility.
- Design a facade so external modules depend only on the public contract.
- Compile and run a multi-package example inside a Java 17+ named module.

## 1. What Is a Package in Java?

A package is a naming namespace for Java types. A source file declares its package at the top of the file using the `package` statement:

~~~java
package com.acme.catalog.api;

public interface ProductCatalog {
}
~~~

Package names are typically lowercase and use reverse domain names to reduce collisions between libraries, such as `com.acme.catalog.api`. The directory structure usually mirrors the package name: the package above resides in the `com/acme/catalog/api` directory.

Packages serve three important roles:

1. **Type organization:** grouping classes, interfaces, enums, records, and annotations by topic.
2. **Name management:** allowing types with the same name to coexist in different packages.
3. **Access scope:** top-level types and members without an access modifier have package-private scope.

A package is a Java language concept. A module is a larger unit in JPMS that contains one or more packages and declares which packages are exposed externally.

### 1.1. The `package` Statement Determines the Actual Package

Directory names are a convention for organizing the source tree; the `package` statement inside the file determines which package a type belongs to. When configuring a build, source directories must be mapped consistently so the compiler can locate the right files.

Each source file has only one `package` declaration at the top. Files declaring the same package name belong to the same package if compiled in a compatible module/class loader environment. In named modules, a package has a single owning module; you should not split the same package across multiple named modules.

### 1.2. A Package Is Not an Encompassing Parent Directory

Package names can have hierarchical segments:

~~~text
com.acme.catalog
com.acme.catalog.api
com.acme.catalog.internal
com.acme.catalog.internal.storage
com.acme.catalog.internal.validation
~~~

These names form distinct packages. `com.acme.catalog.internal.validation` is not the same package as `com.acme.catalog.internal`; it merely shares the same name prefix.

Therefore:

- Package-private types in `com.acme.catalog.internal` cannot be accessed from `com.acme.catalog.internal.validation`.
- Package-private types in `com.acme.catalog.internal.validation` cannot be accessed from `com.acme.catalog.internal.storage`.
- The wildcard import `import com.acme.catalog.internal.*;` applies only to types directly in that package; it does not automatically import types in subpackages.
- Exporting a parent package in the module descriptor does not automatically export its subpackages.

This is an important principle when splitting a large package into subpackages: splitting the name and directory also creates a package-private access boundary.

## 2. Package-Level Access Scope

Java has four access levels for members: `private`, package-private (no modifier), `protected`, and `public`. For top-level types, only `public` or package-private can be used.

| Modifier | Who Can Access? | Common Purpose |
| --- | --- | --- |
| `private` | Inside the declaring class (including access rules among nested classes in the same nest) | Hide state and details of a single class |
| No modifier | Types in the same package | Share helpers among classes in the same package |
| `protected` | Same package and subclasses under protected rules | Support extension via inheritance |
| `public` | Anywhere permitted by package/module access rules | Published API |

### 2.1. What Is Package-Private?

When declaring a class or member without writing `public`, `protected`, or `private`, the default access level is package-private:

~~~java
package com.acme.catalog.internal.validation;

final class ProductNameRules {
    static boolean isValid(String name) {
        return name != null && !name.isBlank();
    }
}
~~~

`ProductNameRules` can only be used directly by types in the `com.acme.catalog.internal.validation` package. A class in `com.acme.catalog.internal` or `com.acme.catalog.internal.storage` cannot import and call it, even though all these packages belong to the same module.

Package-private is useful when multiple classes in the same package need to share a helper or implementation detail without turning that helper into a public API. It also helps the compiler catch accesses that cross the intended boundary.

### 2.2. Package-Private Members

A public class can keep package-private constructors, fields, or methods:

~~~java
package com.acme.catalog.internal.validation;

public final class ProductNameValidator {
    public static boolean isValid(String name) {
        return ProductNameRules.isValid(name);
    }

    static String normalize(String name) {
        return name == null ? "" : name.trim();
    }
}
~~~

Classes in the same package can call `normalize`; classes in other packages can only call the public parts if they have access to the package containing that class. A package-private member does not become public just because the enclosing class is declared public.

### 2.3. `protected` Is Not Simply an Extended Package-Private

`protected` allows access within the same package and allows subclasses in other packages to access the member under Java's inheritance rules. When accessing from another package, there are restrictions on the reference type and subclass relationship.

Do not use `protected` just so a sibling package can call a helper. If two packages need to collaborate, consider an internal public API with a clear responsibility, placing the shared classes in the same package, or designing an appropriate abstraction.

### 2.4. Top-Level Types and Nested Types

A top-level class or interface can be `public` or package-private. If a type only serves the interior of a package, consider keeping it package-private. If you need to organize an auxiliary type inside another class, you can use a nested class with an appropriate modifier.

There is no need to make every class public. Making things more public than necessary causes other parts to depend on implementation details and makes restructuring harder.

## 3. Internal Packages and Exported Packages in JPMS

### 3.1. Internal Packages Are an Architectural Convention

Names such as `internal`, `impl`, `storage`, `validation`, or `mapping` are commonly used to indicate implementation packages. These words are not special Java keywords. The compiler does not automatically protect a package just because its name contains `internal`.

In a named module, module-level protection comes from not exporting that package. For example:

~~~java
module catalog.core {
    exports com.acme.catalog.api;
}
~~~

Module `catalog.core` exposes the `com.acme.catalog.api` package. The packages `com.acme.catalog.internal`, `com.acme.catalog.internal.storage`, and `com.acme.catalog.internal.validation` remain inside the module and are not exposed for other modules to access in the standard way.

### 3.2. `exports` Applies Only to the Named Package

JPMS does not interpret `exports com.acme.catalog.internal.*;` as a wildcard pattern to export an entire package tree. Each `exports` directive applies strictly to the exact package specified.

For example:

~~~java
module catalog.core {
    exports com.acme.catalog.api;
    exports com.acme.catalog.spi;
}
~~~

The two exposed packages are `com.acme.catalog.api` and `com.acme.catalog.spi`. Subpackages or other packages are not automatically exported.

This allows a module to have a small API package and many implementation packages. Internal packages can still use each other's public classes within the same module if the packages and types permit; they do not need to be exported merely for internal communication.

### 3.3. `public` in an Unexported Package Is Still Internal to Other Modules

A class with the `public` modifier in an unexported package can still be used by other packages inside the same module according to Java access rules. However, another module cannot use that class as a normal API because the package is not exported.

Two layers of control must be distinguished:

- **Java access control:** `private`, package-private, `protected`, and `public`.
- **JPMS access control:** module readability and package exports.

Another module may declare `requires catalog.core;`, but that only makes the module readable. It does not automatically grant access to unexported internal packages. Conversely, exporting a package does not turn package-private members into public ones.

### 3.4. Subpackages Are Not Automatically Opened or Exported with Parent Packages

If the module descriptor only contains:

~~~java
module catalog.core {
    exports com.acme.catalog.api;
}
~~~

then `com.acme.catalog.api.dto` is still not exported. If you genuinely need to expose that subpackage, you must add a separate directive:

~~~java
module catalog.core {
    exports com.acme.catalog.api;
    exports com.acme.catalog.api.dto;
}
~~~

Think carefully before exporting many subpackages: each exposed package increases the API surface the module must maintain. You can replace multiple exported packages with one API package containing a facade or appropriate data types if that makes the contract clearer.

### 3.5. `opens` Also Has Package-Specific Scope

If a framework needs deep reflection into an internal package, the module can declare `opens` for the exact package and target module. Opening a package does not automatically open its subpackages. Each package needing reflection must be explicitly opened or reside in an `open module` by deliberate design.

`opens` serves deep reflection; it does not publish a regular API and does not replace `exports`.

## 4. Relationship Between Parent Packages and Subpackages

### 4.1. Naming Relationship Does Not Create an Access Relationship

Consider:

~~~text
com.acme.catalog.internal
com.acme.catalog.internal.storage
com.acme.catalog.internal.validation
~~~

These packages may belong to the same `catalog.core` module, but each package has its own package-private scope. A class in `internal.storage` cannot automatically access package-private types in `internal.validation`.

If you need to share a helper between two packages, decide the boundary clearly:

- If the helper only serves a small group of classes, place them in the same package.
- If the helper must be used across multiple packages, expose a public type or method with a clear purpose inside the module internals.
- If the two parts have different responsibilities, create a small abstraction or internal API instead of directly accessing each other's internals.
- If multiple packages frequently need to share most of their implementation, the package boundaries may be split too finely.

### 4.2. Wildcard Imports Are Not Recursive

The statement:

~~~java
import com.acme.catalog.internal.*;
~~~

only allows referencing top-level types in the `com.acme.catalog.internal` package. It does not import types in `com.acme.catalog.internal.storage` or `com.acme.catalog.internal.validation`.

When using a type in a subpackage, you must import the exact package:

~~~java
import com.acme.catalog.internal.storage.InMemoryProductRepository;
~~~

Wildcard imports do not change access scope. They do not make package-private classes accessible, nor do they bypass JPMS `exports` restrictions.

### 4.3. Avoiding Split Packages

A split package is a situation where the same package name is divided across multiple modules. In the JPMS module graph, ensure each package has a single clearly defined owning module; do not split classes of the same package across multiple named modules.

When extracting modules from an existing codebase, move the entire package to the appropriate owning module and adjust dependencies. Placing classes into separate subpackages is one way to separate namespaces, though you still need to check that their APIs and responsibilities make sense.

## 5. Organizing Internal Packages by Responsibility

A catalog module might have the following structure:

~~~text
catalog.core
├── com.acme.catalog.api
│   ├── ProductCatalog.java
│   └── Catalogs.java
└── com.acme.catalog.internal
    ├── CatalogEngine.java
    ├── storage
    │   └── InMemoryProductRepository.java
    └── validation
        ├── ProductNameValidator.java
        └── ProductNameRules.java
~~~

A common breakdown:

| Package | Responsibility | Suggested Scope |
| --- | --- | --- |
| `api` | Contracts and data types for consumers | Export if other modules need it |
| `internal` | Internal orchestration and implementation | Do not export |
| `internal.storage` | Data access and persistence | Do not export |
| `internal.validation` | Internal validation rules | Do not export |
| `internal.mapping` | Data conversion between internal models | Do not export |
| `spi` | Extension contracts for external providers | Export only when truly needed |

Package names are only one part of the design. Define responsibilities and contracts first, and then decide which package should hold which class.

### 5.1. The `api` Package

The `api` package contains types that other modules need to reference. Keep it stable and avoid depending on implementation classes.

For example, `ProductCatalog` describes product lookup operations. Consumers do not need to know whether the catalog loads data from memory or a database.

### 5.2. The `internal` Package

The `internal` package can contain implementation facades, engines, or coordinators. If used only inside the module, classes can be `public` so other internal packages can call them, without needing to export that package.

Being `public` in an unexported package is not the same as being part of the system's public API. This is how you preserve internal usability within the module without exposing classes outside.

### 5.3. Subpackages by Responsibility

Packages such as `storage`, `validation`, and `mapping` should be separated when they have clear responsibilities and enough content to form a manageable group. Do not create a subpackage for every single class or merely to make folder names look tidy.

If classes across multiple packages frequently access each other's internal helpers, revisit the boundaries. You can group them into the same package, or replace direct dependencies with a small internal API.

### 5.4. `package-info.java`

A `package-info.java` file can be used to hold package-level Javadoc or annotations. For example:

~~~java
/**
 * Internal validation rules for catalog data.
 * This package is not part of the exported module API.
 */
package com.acme.catalog.internal.validation;
~~~

It is useful for documenting the purpose and conventions of a package, especially when a module has several groups of internal packages. This is documentation for developers; comments themselves do not create access boundaries.

## 6. Runnable Example: Public API and Internal Packages

The following example uses two modules:

- `catalog.core`: exports only the API package; keeps engine, storage, and validation internal.
- `catalog.app`: uses only the facade and interface in the API package.

Source structure:

~~~text
src/
├── catalog.core/
│   ├── module-info.java
│   └── com/acme/catalog/
│       ├── api/
│       │   ├── ProductCatalog.java
│       │   └── Catalogs.java
│       └── internal/
│           ├── CatalogEngine.java
│           ├── storage/
│           │   └── InMemoryProductRepository.java
│           └── validation/
│               ├── ProductNameValidator.java
│               └── ProductNameRules.java
└── catalog.app/
    ├── module-info.java
    └── com/acme/app/Main.java
~~~

### 6.1. Module Descriptors

File `src/catalog.core/module-info.java`:

~~~java
module catalog.core {
    exports com.acme.catalog.api;
}
~~~

Only the `com.acme.catalog.api` package is exported. The `internal` package and its subpackages are not automatically exposed.

File `src/catalog.app/module-info.java`:

~~~java
module catalog.app {
    requires catalog.core;
}
~~~

The application reads the `core` module and can only access the API that `core` exports.

### 6.2. API Contract

File `src/catalog.core/com/acme/catalog/api/ProductCatalog.java`:

~~~java
package com.acme.catalog.api;

import java.util.List;

public interface ProductCatalog {
    List<String> listNames();
}
~~~

File `src/catalog.core/com/acme/catalog/api/Catalogs.java`:

~~~java
package com.acme.catalog.api;

import com.acme.catalog.internal.CatalogEngine;

public final class Catalogs {
    private Catalogs() { }

    public static ProductCatalog createDefault() {
        return new CatalogEngine();
    }
}
~~~

External callers only need to know `ProductCatalog` and `Catalogs`. The factory returns the API interface rather than letting consumers depend on `CatalogEngine`.

### 6.3. Engine in the `internal` Package

File `src/catalog.core/com/acme/catalog/internal/CatalogEngine.java`:

~~~java
package com.acme.catalog.internal;

import com.acme.catalog.api.ProductCatalog;
import com.acme.catalog.internal.storage.InMemoryProductRepository;
import com.acme.catalog.internal.validation.ProductNameValidator;
import java.util.List;

public final class CatalogEngine implements ProductCatalog {
    private final InMemoryProductRepository repository =
            new InMemoryProductRepository();

    @Override
    public List<String> listNames() {
        return repository.loadNames().stream()
                .filter(ProductNameValidator::isValid)
                .toList();
    }
}
~~~

The engine can use public classes in internal packages within the same module. It does not need `internal` packages to be exported for other packages in the module to use them.

### 6.4. The `storage` Package

File `src/catalog.core/com/acme/catalog/internal/storage/InMemoryProductRepository.java`:

~~~java
package com.acme.catalog.internal.storage;

import java.util.List;

public final class InMemoryProductRepository {
    public List<String> loadNames() {
        return List.of("Keyboard", "Mouse", "", "Monitor");
    }
}
~~~

The repository is public so `CatalogEngine` in another package can call it. The `storage` package remains unexported, so external applications cannot import this class as a normal API.

### 6.5. The `validation` Package and Package-Private Helpers

File `src/catalog.core/com/acme/catalog/internal/validation/ProductNameValidator.java`:

~~~java
package com.acme.catalog.internal.validation;

public final class ProductNameValidator {
    private ProductNameValidator() { }

    public static boolean isValid(String name) {
        return ProductNameRules.isValid(name);
    }
}
~~~

File `src/catalog.core/com/acme/catalog/internal/validation/ProductNameRules.java`:

~~~java
package com.acme.catalog.internal.validation;

final class ProductNameRules {
    private ProductNameRules() { }

    static boolean isValid(String name) {
        return name != null && !name.isBlank() && name.length() <= 40;
    }
}
~~~

`ProductNameRules` and the `isValid` method are package-private. They are used only inside `com.acme.catalog.internal.validation`. The engine calls through `ProductNameValidator`, a public internal API of the `validation` package.

If `CatalogEngine` tries to import `ProductNameRules` directly, the compiler will reject it because the engine belongs to a different package. Being in the same module does not mean all packages share package-private privileges.

### 6.6. External Application

File `src/catalog.app/com/acme/app/Main.java`:

~~~java
package com.acme.app;

import com.acme.catalog.api.Catalogs;
import com.acme.catalog.api.ProductCatalog;

public final class Main {
    public static void main(String[] args) {
        ProductCatalog catalog = Catalogs.createDefault();
        System.out.println("products=" + catalog.listNames());
    }
}
~~~

The application does not import `CatalogEngine`, `InMemoryProductRepository`, or `ProductNameValidator`. It uses only the contract in the API package.

### 6.7. Compiling and Running

From the directory containing `src`, using JDK 17 or later:

~~~bash
javac --release 17 --module-source-path src -d out -m catalog.core,catalog.app
java --module-path out -m catalog.app/com.acme.app.Main
~~~

Stdout output:

~~~text
products=[Keyboard, Mouse, Monitor]
~~~

The result shows that the validation package filtered out the blank string, the internal packages collaborated within the same module, and the application used only the exported API package.

## 7. How to Verify Package Boundaries

When reviewing a package, check the following questions:

1. Do classes in the package share the same responsibility and tend to change together?
2. Which types need to be public for other packages to use?
3. Which types can be package-private because they only serve classes in the same package?
4. Does this package need to be accessed by other modules, or is it only used internally?
5. If the package has subpackages, do those subpackages have independent responsibilities, or are names just being split arbitrarily?
6. Which packages need to be exported in the module descriptor?
7. Is any package split across multiple named modules?
8. Does an internal change force consumers to modify imports or call implementation classes?

You can inspect the compiled module descriptor using:

~~~bash
java --module-path out --describe-module catalog.core
~~~

The command displays the module name and compiled directives. It helps verify which packages are exported and which module relationships are declared. To verify package-private access, try compiling a snippet from another package that attempts to call that type or member; the compiler should report an error if the boundary is designed properly.

## 8. Common Design Mistakes

- **Assuming subpackages inherit package-private privileges:** subpackages are separate packages; use an internal public API or reorganize packages when sharing is needed.
- **Exporting a parent package and assuming subpackages are also exported:** each package needs its own directive if it must be exposed.
- **Assuming a public class in an internal package is automatically an API:** if the package is not exported, other modules cannot access that class through standard access.
- **Using wildcard imports to import an entire package tree:** wildcards are not recursive and do not bypass access control.
- **Making every class public:** unnecessary `public` exposure leaks details and increases coupling.
- **Creating too many small subpackages:** packages should reflect responsibilities, not just class count.
- **Repeatedly changing modifiers so other packages can directly call package-private helpers:** if sharing is needed, design an intentional internal API.
- **Splitting the same package across multiple named modules:** keep a single owning module per package and avoid split packages.
- **Naming a package `internal` yet exporting it:** naming alone provides no protection; verify the module descriptor.
- **Using `opens` instead of `exports`:** `opens` is for deep reflection, not for publishing a regular API.

## 9. Self-Assessment Checklist

- [ ] Can explain how a package differs from a module.
- [ ] Knows that subpackages are independent packages and do not share package-private privileges with the parent package.
- [ ] Can distinguish between a package-private class and a public class.
- [ ] Knows the scope of `private`, package-private, `protected`, and `public`.
- [ ] Understands that wildcard imports do not import subpackages.
- [ ] Knows that `exports` in the module descriptor applies only to the specified package.
- [ ] Understands that `requires` does not automatically turn internal packages into APIs.
- [ ] Can organize `api` and `internal` packages by responsibility.
- [ ] Knows how to use facades/interfaces to hide engines and repositories.
- [ ] Can identify and avoid split packages in named modules.
- [ ] Knows how to inspect module descriptors and test compilation to verify access boundaries.
