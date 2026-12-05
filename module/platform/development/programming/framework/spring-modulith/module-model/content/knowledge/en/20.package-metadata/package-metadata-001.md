# `package-info.java` and Its Role in the Module Model

`package-info.java` is a Java file used to document a package and declare package-level annotations. In Spring Modulith, this file is a convenient place to attach metadata to an application module and its API packages. For example, `@ApplicationModule` can declare module rules at the base package, while `@NamedInterface` can mark a subpackage as an exposed interface.

With package metadata, architectural intent lives right next to the source code it describes. Spring Modulith reads this metadata when building the module model to determine the module type, allowed dependencies, and named interfaces. However, `package-info.java` is not a Java Platform Module System (JPMS) module descriptor, nor does it alter Java access modifiers or Spring bean configuration on its own.

After this lesson, you will be able to:

- Explain the purpose of `package-info.java` in Java.
- Place package-level annotations in the right location and the right package.
- Use `@ApplicationModule` to declare metadata for a module.
- Use `@NamedInterface` to expose a subpackage.
- Distinguish package metadata from `module-info.java`, Java visibility, and runtime behavior.
- Verify metadata recognized by Spring Modulith using `ApplicationModules`.

## 1. What Is `package-info.java`?

Java allows declaring annotations and documentation at the package level. To do so, a package can contain a source file named exactly `package-info.java`. This file does not contain ordinary classes or interfaces; it contains a package declaration, package annotations, and usually Javadoc describing the package.

For example, the `com.acme.shop.inventory` package might have the following structure:

```text
src/main/java
└── com/acme/shop/inventory
    ├── package-info.java
    ├── InventoryManagement.java
    ├── Reservation.java
    └── internal
        └── StockRepository.java
```

Minimal contents of `package-info.java`:

```java
/**
 * Manages inventory and stock reservations for orders.
 */
package com.acme.shop.inventory;
```

The Javadoc at the top of the file describes the package and can be used when generating JavaDoc documentation. When architectural metadata is needed, place the package-level annotation before the `package` statement:

```java
/**
 * Module owning inventory and the stock reservation workflow.
 */
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory;
```

The annotation appears before the package declaration because it applies to the package declared below it. The package name must match the package of the source files in that directory.

## 2. Why Does Spring Modulith Use Package Metadata?

Spring Modulith models an application by packages. The base package of an application module serves as the anchor for identifying the module; subpackages can contain internal implementations or exposed named interfaces.

Package metadata lets you declare architectural decisions right where they apply:

| Annotation | Typical Location | Role in the Module Model |
|---|---|---|
| `@ApplicationModule` | `package-info.java` of the module base package | Declares metadata such as module type and allowed dependencies |
| `@NamedInterface` | `package-info.java` of an API subpackage | Marks the package as a named interface exposed by the module |
| jMolecules `@Module` | Module base package | Can be used as a module marker when choosing the `explicitly-annotated` strategy |

If using the default `direct-subpackages` detection strategy, direct subpackages of the root package can be recognized as modules without needing `@ApplicationModule`. Even then, `package-info.java` remains useful for adding metadata such as `allowedDependencies` or `type`.

If using `explicitly-annotated`, a module package must be annotated with `@ApplicationModule` or jMolecules `@Module` to be selected as a module. Therefore, the presence of `package-info.java` can be decisive for module detection depending on the application configuration.

## 3. Declaring Module Metadata with `@ApplicationModule`

Place `@ApplicationModule` in `package-info.java` of the module's base package. For example, the `inventory` module only allows dependencies on the `catalog` module:

```java
/**
 * Manages inventory and stock reservations.
 */
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.acme.shop.inventory;
```

This annotation attaches metadata to the `com.acme.shop.inventory` package. Spring Modulith reads `allowedDependencies` when creating the module model and verifying dependencies. If code in `inventory` references another module besides `catalog` that is not permitted under the corresponding rules, `ApplicationModules.verify()` can report a violation.

You can also declare the module type explicitly:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED,
        allowedDependencies = "catalog"
)
package com.acme.shop.inventory;
```

`CLOSED` is the default type. A closed module restricts access from other modules to its base package and exposed named interfaces. Use `OPEN` when migrating a legacy codebase or when expanded package access semantics are needed; doing so affects access boundaries and cycle detection.

`@ApplicationModule` describes rules for the module. The annotation does not by itself prevent the Java compiler from compiling certain `public` references that violate architectural rules. Run `ApplicationModules.verify()` in an architecture test to enforce those rules.

## 4. Declaring Named Interfaces with `@NamedInterface`

A module can expose part of its API located in a subpackage. Create `package-info.java` directly in that subpackage and attach `@NamedInterface`.

For example, the `inventory` module has an `spi` package containing integration contracts:

```text
com.acme.shop.inventory
├── package-info.java
├── InventoryManagement.java
├── internal
│   └── DefaultInventoryService.java
└── spi
    ├── package-info.java
    ├── StockReservation.java
    └── ReservationResult.java
```

In `src/main/java/com/acme/shop/inventory/spi/package-info.java`:

```java
/**
 * Integration contracts exposed by the inventory module.
 */
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

The exposed type in the package:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {

    ReservationResult reserve(String sku, int quantity);
}
```

Another module can declare a dependency on this named interface using the `inventory::spi` identifier:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::spi"
)
package com.acme.shop.checkout;
```

The part before `::` is the module name; the part after is the named interface name. The `inventory.spi` package is marked as a named interface called `spi`, so consuming modules can reference the contract via the named interface instead of accessing an arbitrary internal package.

`@NamedInterface` can also be placed directly on a type when you only want to assign one or a specific group of types to a named interface. Marking at the package level via `package-info.java` is appropriate when the entire package forms an exposed contract.

## 5. Multiple Packages Can Have Multiple `package-info.java` Files

Each package can have its own `package-info.java` file. The base package's metadata file and a subpackage's metadata file serve different purposes.

```text
com.acme.shop.inventory
├── package-info.java           <- @ApplicationModule
├── InventoryManagement.java
├── internal
│   ├── package-info.java       <- Internal Javadoc/metadata if needed
│   └── StockRepository.java
└── spi
    ├── package-info.java      <- @NamedInterface("spi")
    └── StockReservation.java
```

For example, the file in the base package:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.acme.shop.inventory;
```

The file in the `spi` package:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

The two annotations attach to two different packages. `@ApplicationModule` describes the `inventory` module; `@NamedInterface` marks the `inventory.spi` subpackage as an API exposed by the owning module. Do not put both annotations in one file expecting them to apply to two different packages: one `package-info.java` declares only one package.

## 6. Package Annotation Syntax and Fully Qualified Names

In Java, package annotations precede the package declaration. Import declarations follow the package declaration, so you cannot write an ordinary `import` statement at the top of `package-info.java` and then use the short annotation name before the package statement.

Therefore, the clear and safe approach is to use the fully qualified name of the annotation:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

If there are multiple package annotations, place them consecutively before the package declaration:

```java
@org.springframework.lang.NonNullApi
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

This example applies both Spring's nullability metadata and named interface metadata to the same package. Only add annotations that the project actually uses and for which the corresponding dependency is present.

## 7. `package-info.java` vs. `module-info.java`

The two files have similar names but serve different roles:

| Criterion | `package-info.java` | `module-info.java` |
|---|---|---|
| Scope | One Java package | One Java Platform Module System module |
| Purpose | Javadoc and package-level annotations | Declares a JPMS module, `requires`, `exports`, `opens`, `uses`, `provides` |
| Spring Modulith | Attaches metadata for application modules and named interfaces | Not the usual way to declare a Spring Modulith application module |
| Impact on Java visibility | Does not alter access modifiers on its own | Can restrict package accessibility via JPMS exports/opens |
| Quantity | Can have one file per package | One module descriptor per JPMS module |

Spring Modulith organizes modules at the application level based on packages and metadata. You do not need to create `module-info.java` for a direct subpackage to be recognized as an application module under the default detection strategy.

## 8. Package Metadata Does Not Replace Java Visibility

`@NamedInterface` marks a package as an API in the architectural model. It does not turn a package-private class into `public`, does not make private methods callable from other packages, and does not change Java access rules.

For example, a type that needs to be imported by another module must have the appropriate visibility:

```java
package com.acme.shop.inventory.spi;

public interface StockReservation {
    boolean reserve(String sku, int quantity);
}
```

If the top-level interface is declared without `public`, code in the `checkout` package cannot import it under Java rules, even if the package is annotated with `@NamedInterface("spi")`.

Conversely, a `public` class in the `inventory.internal` package can still be imported from another package as far as the Java compiler is concerned. If the `inventory` module is `CLOSED`, Spring Modulith can detect and report a module boundary violation. Therefore, Java visibility and module visibility are two layers of rules that must be understood together.

## 9. How Is Metadata Incorporated into the Module Model?

`package-info.java` is compiled into package metadata in bytecode. Annotations with appropriate retention can be read by the framework when analyzing packages. Spring Modulith uses this metadata alongside package structure and type references to build the application module arrangement.

You can observe the result using `ApplicationModules`:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleMetadataInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(module -> {
            System.out.println(module.getIdentifier());
            System.out.println(module.getBasePackage());
            System.out.println(module.getNamedInterfaces());
        });

        modules.verify();
    }
}
```

The output lets you inspect the logical identifier, base package, and named interfaces recognized by Spring Modulith. `verify()` goes on to check module rules such as dependencies, package access, and cycles.

In an architecture test, use the main application class:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesPackageMetadata() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If metadata is not recognized, check whether the file is named `package-info.java`, whether the package statement matches the directory path, and whether the annotation appears before the package declaration. Also ensure the file belongs to a source set compiled onto the test classpath.

## 10. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `@ApplicationModule` is not recognized | File is in the wrong package or package declaration is wrong | Place `package-info.java` in the right directory and check the package name |
| Named interface does not appear | `@NamedInterface` placed in a different package than the API package | Place the annotation in `package-info.java` of the exact API package |
| Using short annotation name fails to compile | Imports cannot precede the package declaration | Use the fully qualified annotation name |
| Class in named interface cannot be imported | Top-level type lacks `public` | Declare `public` on types intended for use outside the package |
| Another module can still access internal `public` classes in the IDE | The Java compiler does not enforce Spring Modulith module rules on its own | Run `ApplicationModules.verify()` to check module boundaries |
| Module not detected when using `explicitly-annotated` | Module package lacks `@ApplicationModule` or jMolecules `@Module` | Add the appropriate annotation |
| Thinking `package-info.java` replaces `module-info.java` | Confusing package metadata with a JPMS descriptor | Choose the mechanism for the right goal: Spring Modulith module model or Java platform module |

## 11. Key Takeaways

`package-info.java` documents a Java package using Javadoc and package-level annotations. In Spring Modulith, `@ApplicationModule` on the base package declares module metadata; `@NamedInterface` on a subpackage marks an exposed API. Each package has its own metadata file, and annotations must precede the package declaration. Package metadata is read when building the module model, but it does not change Java visibility, create Spring beans, or replace `module-info.java`. Combine metadata with `ApplicationModules.verify()` to enforce architectural boundaries.

## References

- [Java Language Specification – Package Declarations and Package Annotations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html)
- [Java API – Package](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Package.html)
- [Spring Modulith Fundamentals – Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API – `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API – `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API – `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
