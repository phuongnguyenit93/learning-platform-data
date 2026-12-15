# Module descriptors with `requires`, `exports`, and `opens` in Java 27

As a Java application grows, merely organizing code into packages is no longer enough to express **which library depends on which library** and **which parts of a library are allowed to be used from outside**. The Java Platform Module System (JPMS) solves this problem with **named modules** and the `module-info.java` descriptor file.

In the **Modules and Library Packaging** chapter of the **Java 27** track, the three most important directives in a module descriptor are:

- **`requires`**: which modules this module needs to read in order to use the APIs they provide.
- **`exports`**: which packages form the public API intended for other modules to use via ordinary Java code.
- **`opens`**: which packages allow other modules to perform **deep reflection** at runtime, such as a framework needing to access non-`public` constructors or fields.

The three directives solve three different problems. One module can read another module yet still be unable to access unexported packages; conversely, a package can be opened for reflection without becoming a public API that can be directly imported and used.

This lesson presents the rules of **Java SE 27**, along with examples for organizing multiple modules, compiling, packaging, and debugging; it does not rely on outdated JDK internal access mechanisms.

## 1. Where does `module-info.java` live and what is its role?

A named module typically contains multiple packages and one module descriptor:

```text
src/
└── com.example.catalog/
    ├── module-info.java
    └── com/example/catalog/
        ├── api/Catalog.java
        └── internal/CatalogStore.java
```

The contents of `module-info.java` are a **module declaration**:

```java
module com.example.catalog {
    requires java.logging;
    exports com.example.catalog.api;
}
```

This syntax declares the module name, dependencies, and packages the module wishes to expose. It does not declare an ordinary Java class, does not need `package ...;`, and should not be written as a class with `main()`.

Upon compilation, the compiler produces `module-info.class`. For a **modular JAR**, the compiled descriptor sits at the root of the JAR and is used by the JVM/module tools to build the **module graph**.

### 1.1. How does a module differ from a package and a JAR?

| Concept | Question answered | Example |
| --- | --- | --- |
| Package | Which namespace does the class/interface belong to? | `com.example.catalog.api` |
| Module | Which group of packages forms a unit with explicit dependencies and encapsulation? | `com.example.catalog` |
| JAR | Which distribution archive holds the classes/resources? | `catalog.jar` |
| Module descriptor | Who does the module depend on, and which packages does it export or open? | `module-info.java` |

A modular JAR usually contains one named module. However, **a module is not identical to a JAR**: during development, a module can reside in a directory containing `module-info.class` and other classes.

By default, a package is **not exported** just because it contains `public` classes. Not every `public` class in a module forms part of the public API for other modules.

### 1.2. Module graph and readability

JPMS resolves dependencies by configuring a set of modules at compile time or runtime. When module `com.example.app` reads module `com.example.catalog`, it can use packages that `com.example.catalog` **exports to** `com.example.app`, provided ordinary Java access rules also permit it.

```text
com.example.app
      |
      | requires
      v
com.example.catalog
      |
      | requires
      v
java.logging
```

Placing a module on `--module-path` **does not automatically** make every other module read it. You must distinguish between an **observable module**, a **resolved module**, and **readability** between modules in the configuration.

## 2. General syntax of a module descriptor

Example of a descriptor with multiple directives:

```java
module com.example.catalog {
    requires java.logging;
    requires transitive com.example.model;
    requires static com.example.annotations;

    exports com.example.catalog.api;
    exports com.example.catalog.spi to com.example.partner;

    opens com.example.catalog.internal to com.example.inspector;

    uses com.example.catalog.spi.PriceProvider;
}
```

Where:

- `requires java.logging`: the module needs to read module `java.logging`.
- `requires transitive com.example.model`: modules reading `com.example.catalog` also read `com.example.model` according to readability rules.
- `requires static com.example.annotations`: dependency required for compile-time checks but **not required to be present at runtime**.
- `exports com.example.catalog.api`: API package usable by any module with appropriate readability.
- `exports ... to com.example.partner`: exposes the package only to the named module.
- `opens ... to com.example.inspector`: allows deep reflection from the specified module at runtime.
- `uses ...`: declares that the module consumes a service interface; this belongs to the service mechanism and is briefly covered near the end of the lesson.

The names above are illustrative. Directives are valid only when the declared modules/packages/types match the actual contents of the project.

`java.base` is special: every named module **implicitly reads `java.base`**, so there is no need to add `requires java.base;` to use `String`, `List`, `Objects`, or `System`.

## 3. `requires`: declaring dependencies and module readability

A simple declaration:

```java
module com.example.billing {
    requires java.sql;
}
```

It allows code in `com.example.billing` to reference public APIs in packages exported by module `java.sql`. The fact that `java.sql` is built into the JDK does not mean your module automatically reads it without `requires`.

Example:

```java
package com.example.billing;

import java.sql.Connection;

public interface ConnectionConsumer {
    void accept(Connection connection);
}
```

`java.sql.Connection` belongs to an API exported by `java.sql`, but the module containing `ConnectionConsumer` needs readability to `java.sql`.

**Note:** `requires` does not automatically grant access to every class in the other module. It only establishes readability; `exports`, type/member access modifiers, and other Java rules are still checked.

### 3.1. `requires transitive`: propagating dependencies to API consumers

Suppose `com.example.catalog.api.Catalog` returns `com.example.model.Item` in a public signature. Callers of Catalog typically also need to access the `Item` type.

In `com.example.model/module-info.java`:

```java
module com.example.model {
    exports com.example.model;
}
```

In `com.example.catalog/module-info.java`:

```java
module com.example.catalog {
    requires transitive com.example.model;
    exports com.example.catalog.api;
}
```

In `com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.catalog;
}
```

Code in `com.example.app` can use the public API of `com.example.model` because:

1. `com.example.app` reads `com.example.catalog`.
2. `com.example.catalog` has `requires transitive com.example.model`.
3. `com.example.model` exports the package `com.example.model`.

Diagram:

```text
com.example.app
       |
       | requires
       v
com.example.catalog
       |
       | requires transitive
       v
com.example.model

=> com.example.app receives implied readability to com.example.model
```

**`requires transitive` does not export packages on behalf of the dependency module.** If `com.example.model` does not export `com.example.model`, app still cannot freely import types in that package.

When to use it? When types from a dependency module appear in the **public API** of the current module and consumers must work with those types. Do not use `transitive` for every internal dependency, as it widens the library's dependency contract and couples the module graph more tightly than necessary.

### 3.2. `requires static`: compile-time required, runtime optional

The `requires static` directive does not mean the dependency is a `static` member of a Java class. It expresses a **compile-time dependency**.

```java
module com.example.billing {
    requires static com.example.annotations;
    exports com.example.billing.api;
}
```

Here `com.example.annotations` must be observable when compiling the module, but does not have to be resolved or present when running the application.

Typical scenario: a module uses annotations for the compiler or build tools and does not need that annotation API at runtime. Consider the retention policy and whether any library/framework looks up that annotation at runtime before concluding the dependency can be absent.

**Do not use `requires static` to hide a dependency that is actually needed at runtime.** If code instantiates a class or calls an API from an optional module when that module is absent, the application can still fail because the type cannot be found or the module was not resolved. Optional dependencies require proper feature detection/fallback design.

### 3.3. Distinguishing the three dependency forms

| Directive | Required at compile time? | Must be resolved at runtime? | Propagates readability to modules reading the current module? |
| --- | --- | --- | --- |
| `requires other.module;` | Yes | Yes, in the relevant configuration | No |
| `requires transitive other.module;` | Yes | Yes, in the relevant configuration | Yes |
| `requires static other.module;` | Yes | Optional | No |

The JLS also allows combining `static` and `transitive`. This case has specialized semantics for optional dependencies and implied readability; there is no need to use it unless the library has a clear requirement.

## 4. `exports`: defining the API at package level

`exports` allows **code in other modules** to access `public` types and members permitted by ordinary Java rules, provided the consumer **reads the exporting module**.

```java
module com.example.catalog {
    exports com.example.catalog.api;
}
```

Suppose the module contains:

```text
com.example.catalog.api.Catalog       (public class)
com.example.catalog.internal.Store   (public class)
```

Code in another module can import `Catalog`, but cannot import `Store` if the `internal` package is not exported, even though `Store` is declared `public`.

```java
import com.example.catalog.api.Catalog;       // Valid with readability
// import com.example.catalog.internal.Store; // Invalid under JPMS
```

### 4.1. Exporting packages, not individual classes

The `exports` syntax takes a **package name**, not a class name:

```java
module com.example.catalog {
    exports com.example.catalog.api;
}
```

There is no valid directive like `exports com.example.catalog.api.Catalog;` if that is a class name. To keep a class out of the API, place it in an internal package or avoid declaring it `public` (depending on needs within the package).

Exporting a package **does not make `private`, package-private, or `protected` members `public`**. Type/member-level access rules remain in effect.

### 4.2. Exports do not cascade to subpackages

If `com.example.catalog.api` is exported, the package `com.example.catalog.api.internal` is **not automatically exported**.

```java
module com.example.catalog {
    exports com.example.catalog.api;
    // com.example.catalog.api.internal remains encapsulated
}
```

Hierarchical package names do not mean a directive applies recursively to all packages sharing the same prefix.

### 4.3. Qualified exports: only for specified modules

Sometimes only a specific module you choose is allowed to use a supporting package:

```java
module com.example.catalog {
    exports com.example.catalog.api;
    exports com.example.catalog.spi to com.example.partner;
}
```

`com.example.partner` can access package `com.example.catalog.spi` when it has readability, whereas other modules are not granted access by this directive.

Qualified exports are useful for controlled integration or modules you own in the same system, but they also create coupling to the **target module name**. If a module is renamed or the application is split, the descriptor must be reviewed.

**Do not treat `exports ... to ...` as a security boundary against malicious code.** JPMS is a runtime encapsulation and access mechanism, not a user-level data authorization system or security sandbox.

## 5. `opens`: opening a package for deep reflection at runtime

Many frameworks need to read or instantiate objects without directly calling public methods in source code. For example, mappers, serializers, or dependency injection containers may use the Reflection API to:

- Find constructors.
- Read metadata.
- Attempt to invoke non-`public` constructors.
- Access private fields or non-`public` methods via `setAccessible(true)`.

`opens` enables **suppression of Java language access checks at runtime** for a package toward the specified modules, under Reflection API rules.

```java
module com.example.catalog {
    exports com.example.catalog.api;
    opens com.example.catalog.internal to com.example.inspector;
}
```

Consequences:

1. `com.example.inspector` can use deep reflection on the `internal` package if the reflection steps are valid.
2. `opens` does **not** allow code in `com.example.inspector` to `import com.example.catalog.internal.Store;` and call `Store` directly as an exported API.
3. Modules not listed in `to` do not receive deep reflection access from this directive.

To open a package to **all modules**, use:

```java
module com.example.catalog {
    opens com.example.catalog.dto;
}
```

### 5.1. Ordinary reflection differs from deep reflection

An exported package can have its `public` APIs accessed by modules with readability under Java rules. Where the Reflection API allows, public members of public types in an exported package can be invoked without `opens`.

**Deep reflection** is bypassing normal access checks, typically by calling `setAccessible(true)` on a private field/constructor of a type in another module. This case is **not granted merely by `exports`**.

Do not conclude "using reflection always requires opens." Check whether the framework needs access to **public API** or **private members**. Opening extra packages unnecessarily reduces encapsulation.

### 5.2. `setAccessible(true)` does not bypass JPMS on its own

Suppose module `com.example.inspector` has:

```java
Class<?> type =
    Class.forName("com.example.catalog.internal.SecretConfiguration");

var field = type.getDeclaredField("endpoint");
field.setAccessible(true); // Requires the package to be open to the caller module
```

If the `internal` package is not open to the caller, calling `setAccessible(true)` can throw `InaccessibleObjectException`. Java also provides `trySetAccessible()`, allowing code to check whether access can be opened via the API instead of assuming it will succeed.

The error message typically names the module and package, helping identify which descriptor needs an `opens` adjustment.

## 6. `exports` and `opens` can coexist on the same package

A package that is both public API and requires deep access by a framework can be **exported** and **opened**:

```java
module com.example.api {
    exports com.example.api.dto;
    opens com.example.api.dto to com.example.json;
}
```

Thus:
- Every module reading `com.example.api` can use public types/members in `dto`.
- `com.example.json` also has deep reflection access to the `dto` package.
- Other modules do not gain deep reflection on private members merely because the package is exported.

Comparison table:

| Property | `exports p;` | `opens p;` |
| --- | --- | --- |
| Allows other modules to `import` public types given readability | Yes | No |
| Supports direct access to public members under Java rules | Yes | Not granted on its own |
| Allows deep reflection from authorized modules | Not by default | Yes |
| Applies at compile time | Yes | Does not grant direct API access |
| Applies at runtime | Yes | Yes |
| Supports `to module.name` form | Yes | Yes |

Remember: `requires` is the direction **"who do I need to read"**, while `exports` and `opens` are the direction **"who can access which parts of me"**, through two distinct access mechanisms.

## 7. `open module`: opening all packages for reflection

Instead of `module`, you can declare:

```java
open module com.example.legacyintegration {
    requires java.logging;
    exports com.example.legacyintegration.api;
}
```

This is an **open module**. At runtime, **all packages** in the module are open for deep reflection from other modules.

Important:
- `open module` **does not automatically export all packages** for direct importing.
- To let code in other modules use the public API, you must still declare `exports` for the necessary packages.
- You cannot include separate `opens ...` directives inside an `open module`, because every package is already open by the semantics of the declaration.
- Opening the entire module weakens encapsulation boundaries; prefer `opens p to framework.module` with the smallest possible scope.

An `open module` can be a controlled transition measure for applications with many runtime tools needing deep reflection, but it should not be the default for a library aiming to maintain clear API boundaries.

## 8. Complete example: 4 modules working together

The example below demonstrates three directives simultaneously: `requires transitive`, `exports`, and `opens to`. All source code is syntactically valid in Java 27.

### 8.1. Directory layout

```text
project/
└── src/
    ├── com.example.model/
    │   ├── module-info.java
    │   └── com/example/model/Item.java
    ├── com.example.catalog/
    │   ├── module-info.java
    │   └── com/example/catalog/
    │       ├── api/Catalog.java
    │       └── internal/SecretConfiguration.java
    ├── com.example.app/
    │   ├── module-info.java
    │   └── com/example/app/Main.java
    └── com.example.inspector/
        ├── module-info.java
        └── com/example/inspector/Main.java
```

### 8.2. Data module: `com.example.model`

`src/com.example.model/module-info.java`:

```java
module com.example.model {
    exports com.example.model;
}
```

`src/com.example.model/com/example/model/Item.java`:

```java
package com.example.model;

public record Item(String id) {
    public Item {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
    }
}
```

`Item` is an immutable record used as a component in the Catalog library's public API.

### 8.3. Library module: `com.example.catalog`

`src/com.example.catalog/module-info.java`:

```java
module com.example.catalog {
    requires transitive com.example.model;

    exports com.example.catalog.api;
    opens com.example.catalog.internal to com.example.inspector;
}
```

`src/com.example.catalog/com/example/catalog/api/Catalog.java`:

```java
package com.example.catalog.api;

import com.example.model.Item;

public final class Catalog {
    public Item findItem(String id) {
        return new Item(id);
    }
}
```

`src/com.example.catalog/com/example/catalog/internal/SecretConfiguration.java`:

```java
package com.example.catalog.internal;

public final class SecretConfiguration {
    private final String endpoint = "https://example.invalid/catalog";

    public SecretConfiguration() {
    }
}
```

`SecretConfiguration` is intentionally placed in an **unexported** package. The purpose is to illustrate reflection, not how to store real secrets: hardcoding tokens or credentials into classes is poor security design.

### 8.4. Application module: `com.example.app`

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.catalog;
}
```

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.catalog.api.Catalog;
import com.example.model.Item;

public class Main {
    public static void main(String[] args) {
        Item item = new Catalog().findItem("A-42");
        System.out.println(item.id());
    }
}
```

Here `com.example.app` **does not declare** `requires com.example.model;` yet still uses `Item`: `com.example.catalog` has `requires transitive com.example.model` and `com.example.model` exports its public package.

If you change the directive in Catalog to an ordinary `requires com.example.model;`, App must add `requires com.example.model;` to reference `Item` directly.

### 8.5. Reflection-using module: `com.example.inspector`

`src/com.example.inspector/module-info.java`:

```java
module com.example.inspector {
    requires com.example.catalog;
}
```

`src/com.example.inspector/com/example/inspector/Main.java`:

```java
package com.example.inspector;

public class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        Class<?> type = Class.forName(
            "com.example.catalog.internal.SecretConfiguration"
        );

        var ctor = type.getDeclaredConstructor();
        ctor.setAccessible(true);
        Object configuration = ctor.newInstance();

        var field = type.getDeclaredField("endpoint");
        field.setAccessible(true);
        System.out.println(field.get(configuration));
    }
}
```

Although `SecretConfiguration` is `public`, its package is not exported, so neither App nor Inspector can import it as an ordinary API. However, Inspector has deep reflection permission because Catalog declares:

```java
opens com.example.catalog.internal to com.example.inspector;
```

Note: `opens` does not guarantee that every reflection call will succeed. Reflection also depends on signatures, actual constructors, exceptions inside constructors, and other conditions. The example above is designed with a no-argument constructor to focus on access checks.

### 8.6. Compiling multiple modules

From the `project` directory, run:

```text
javac --module-source-path src -d mods -m com.example.model,com.example.catalog,com.example.app,com.example.inspector
```

`--module-source-path src` expects the `src/<module-name>/...` layout. `-d mods` generates output per module under `mods`. `-m` specifies which modules to compile, and the compiler resolves the necessary dependencies.

Run the two application modules:

```text
java --module-path mods -m com.example.app/com.example.app.Main
java --module-path mods -m com.example.inspector/com.example.inspector.Main
```

Corresponding output:

```text
A-42
https://example.invalid/catalog
```

File paths, path separators, and quoting in real scripts depend on the operating system; the example commands do not need a module path list separator because `mods` is a single directory.

### 8.7. Experimenting with descriptor changes to observe differences

| Change | Expected result |
| --- | --- |
| Remove `requires com.example.catalog` from App | App cannot read Catalog; compiling code importing Catalog fails |
| Remove `exports com.example.catalog.api` from Catalog | App cannot directly access Catalog through the API package |
| Change `requires transitive com.example.model` to `requires com.example.model` | App must add `requires com.example.model` to directly use `Item` |
| Remove `opens ... to com.example.inspector` | `setAccessible(true)` in Inspector is denied and can throw `InaccessibleObjectException` |
| Replace `opens` with `exports com.example.catalog.internal` | Direct public API access may be granted, but deep reflection on private fields is still not granted |
| Replace `exports ...` with `opens ...` on an API package | App cannot directly import that API solely through `opens` |

These scenarios show that each directive is a **verifiable** part of the module contract.

## 9. Packaging into modular JARs

Once the modules are compiled into `mods`, create a JAR for each module. From the `project` directory:

```text
mkdir dist

jar --create --file dist/com.example.model.jar -C mods/com.example.model .
jar --create --file dist/com.example.catalog.jar -C mods/com.example.catalog .
jar --create --file dist/com.example.app.jar -C mods/com.example.app .
jar --create --file dist/com.example.inspector.jar -C mods/com.example.inspector .
```

These JARs contain `module-info.class` at the root, making them **modular JARs**. `jar` can create modular JARs and inspect module descriptors.

Run from the JARs:

```text
java --module-path dist -m com.example.app/com.example.app.Main
java --module-path dist -m com.example.inspector/com.example.inspector.Main
```

Inspect the library's descriptor:

```text
jar --describe-module --file dist/com.example.catalog.jar
```

The tool may display the descriptor in a normalized form differing from the declaration order in source, but semantically it must reflect the corresponding `requires transitive`, `exports`, and `opens`.

**Do not conclude that placing JARs on `--module-path` is enough for every class to be loaded and read by every module.** The JVM configures the module graph from root modules and dependencies; module names, exports, and opens are still enforced.

## 10. Checking read edges, exports, and opens at runtime

Java provides an API to reflect on module information:

```java
Module current = Main.class.getModule();
System.out.println(current.getName());
```

Readability and module-level access can be checked:

```java
Module app = com.example.app.Main.class.getModule();
Module catalog = com.example.catalog.api.Catalog.class.getModule();

System.out.println(app.canRead(catalog));
System.out.println(catalog.isExported("com.example.catalog.api", app));
```

The check snippet above is an **illustration placed inside a module that has permission to reference those classes**. It cannot be placed directly in just any module because code referencing `com.example.app.Main` might not read module App; the `Module` methods themselves can be used in appropriately structured code to observe the module graph.

Useful APIs:

- `Class::getModule`: obtains the `Module` containing the type.
- `Module::canRead`: checks a read edge.
- `Module::isExported`: checks whether a package is exported unconditionally or to a specified module.
- `Module::isOpen`: checks whether a package is open unconditionally or to a specified module.
- `ModuleDescriptor` (via `getDescriptor`): describes the directives of a named module.

Distinguish descriptor checks from runtime checks: the VM may apply additional options such as `--add-exports`, `--add-opens`, or `--add-reads` beyond the directives recorded in the JAR.

## 11. Debugging `requires` and module resolution

### 11.1. "Module not found"

A common runtime error is:

```text
java.lang.module.FindException: Module com.example.catalog not found
```

Questions to check:

1. Is the module's JAR or class directory on `--module-path`?
2. Does the module name in the descriptor match the name declared in `requires` or `-m`?
3. Has the module been compiled and does the JAR contain `module-info.class`?
4. Is there a dependency module that has not been provided or cannot be resolved?
5. Was the library mistakenly placed on the classpath instead of the module path?

Helpful commands:

```text
java --module-path dist --list-modules
java --module-path dist --describe-module com.example.catalog
jar --describe-module --file dist/com.example.catalog.jar
```

These commands show observable modules and descriptors as understood by the runtime/tools. `java --describe-module` can describe a module by name on the supplied module path.

### 11.2. "package is not visible"

When the compiler reports that a package is not visible, it is usually because **the target module is not read** or **the package is not exported**:

- Check `requires` in the consuming module.
- Check `exports` in the providing module.
- Check the `to` target when using qualified exports.
- Check that the type/member actually has appropriate `public` visibility.
- Check that no two modules cause a split-package conflict in the configuration.

Do not fix these errors by mass-changing `private` to `public`. If a package is not exported, changing access modifiers will not fix the JPMS issue.

### 11.3. `InaccessibleObjectException`

An error when a framework attempts `setAccessible(true)` usually indicates that **the package is not opened to the right caller module**.

How to resolve:

1. Identify the **module containing the type** and the **type's package**.
2. Identify the **module actually performing reflection**; it is not necessarily the main application module.
3. Open the specific package to the specific framework module, if deep reflection is truly needed.
4. Prefer designing a public API or appropriate constructor if the framework does not need private access.
5. Write integration tests to catch this error when upgrading frameworks/JDKs.

Example of a reasonable descriptor:

```java
module com.example.orders {
    requires com.example.serializer;

    exports com.example.orders.api;
    opens com.example.orders.dto to com.example.serializer;
}
```

The source code above only illustrates the contract between modules; do not assume any specific JSON library uses the exact module name `com.example.serializer`.

## 12. Options `--add-reads`, `--add-exports`, and `--add-opens`

The Java launcher and compiler provide options to **add module edges** in special integration or testing cases:

| Option | Primary effect | When to consider |
| --- | --- | --- |
| `--add-reads` | Adds module readability | Migration/integration with special dependency graphs |
| `--add-exports` | Grants access to public types/members of a package | Testing or integration relying on an unexported package |
| `--add-opens` | Grants deep reflection access to a package | Framework/tests needing access to private members |

Runtime syntax example:

```text
java --module-path dist --add-opens=com.example.catalog/com.example.catalog.internal=com.example.inspector -m com.example.inspector/com.example.inspector.Main
```

In the complete example above, this flag is **not needed**, because the descriptor already grants the corresponding `opens`. If you remove the `opens` directive for testing, the flag can be used **temporarily** when analyzing behavior.

This is **not a default replacement** for a proper module descriptor. These flags:
- Create a runtime configuration that differs from the contract expressed in source/JARs.
- Are easily forgotten when switching environments or building runtime images.
- Can widen access beyond what is needed, especially when opening internal packages.

In modern Java, JDK internal packages are strongly encapsulated under current policy. Do not build new applications relying on unauthorized access to JDK internals or the `--illegal-access` option from outdated migration guides; use supported public APIs.

## 13. Does `requires` manage dependency versions?

**No.** In `module-info.java`, `requires com.example.catalog;` specifies a **module name**, not minimum/maximum version constraints in Maven/Gradle syntax:

```java
module com.example.app {
    requires com.example.catalog;
}
```

Selecting artifact versions, downloading dependencies, resolving conflicts, and assembling the module path at build/deployment time remain the responsibility of the build process, package manager, or distribution system. `module-info.class` can carry version metadata in some packaging workflows, but `requires` syntax does not allow version constraints like `requires catalog >= 2.0;`.

A well-defined dependency graph **does not by itself** guarantee binary/API compatibility between libraries. Maintain separate testing, version management, and release policies.

## 14. Qualified exports/opens and library architecture

When developing a modular library, organizing packages by responsibility makes descriptors easier to understand:

```text
com.example.payment.api        API for clients
com.example.payment.spi        Extension points for known integrations
com.example.payment.internal   Implementation details
com.example.payment.dto        Data types that serializers may need
```

Illustrative descriptor:

```java
module com.example.payment {
    requires java.logging;

    exports com.example.payment.api;
    exports com.example.payment.spi to com.example.partner;

    opens com.example.payment.dto to com.example.serializer;
}
```

Choose directives according to the contract:
- Public API for all clients: `exports api`.
- API for specific known internal/partner modules: `exports spi to ...`.
- Package whose private state a framework needs to reflect on: `opens dto to ...`.
- Implementation details not accessible from outside: neither exported nor opened.
- Dependency appearing in public API signatures: consider `requires transitive`.

**There is no need to export all packages.** The goal of modules is **strong encapsulation**: expose only what belongs to the actual usage contract.

### 14.1. Avoiding split packages

Do not place the same package, such as `com.example.common`, across two named modules in a module configuration where read relationships cause package overlap/invalid resolution.

Choose unique package names per module or refactor into a single module owning that package. Be especially careful when splitting a large JAR into multiple modules where several legacy JARs shared a package.

### 14.2. Multiple modules do not automatically mean multiple class loaders

JPMS manages module identity, readability, and encapsulation. Modules do not equate to a rule of "one class loader per module." Class-loader arrangement depends on module layers and the runtime; do not design logic assuming one class loader per module.

### 14.3. Sharing internal packages is not the default choice

If you repeatedly need `exports internal to ...` for many modules, revisit the boundaries: should that supporting API become a well-defined `spi` package? Qualified exports are a useful tool, not a substitute for stable module interface design.

## 15. `uses` and `provides`: related but outside the main scope of this lesson

A module does not only provide class APIs. It can declare **service consumption** and **service provision**:

```java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.Codec;
}
```

Implementation module:

```java
module com.example.impl {
    requires com.example.spi;
    provides com.example.spi.Codec
        with com.example.impl.DefaultCodec;
}
```

This is the `ServiceLoader` contract. A `provides` directive does not mean you must export the package containing the provider implementation as a public API. However, the **service type** and readability to the module containing the service interface must be properly designed.

`uses` and `provides` are valid directives in Java 27 module descriptors, though the focus of this lesson remains dependency readability (`requires`), API visibility (`exports`), and reflection openness (`opens`). When building a plugin architecture, study service binding and how module resolution selects providers.

## 16. Classpath, module path, and automatic modules during migration

You can continue using libraries on the **classpath**; code outside a named module typically resides in the **unnamed module**. JPMS does not force every application or dependency to convert to named modules immediately.

For a JAR **without `module-info.class`** on the module path, the runtime can treat it as an **automatic module**. Automatic modules follow special rules to support migration—for example, their packages are treated as exported and open. An automatic module name can be derived from the JAR filename or metadata, so determine a stable name before writing it into another module's `requires`.

Good practices:
- For new libraries with clear module contracts, provide an official modular JAR.
- When using unmodularized third-party libraries, inspect the actual module name with `jar --describe-module`.
- Avoid relying on automatic modules permanently when strong encapsulation and stable APIs are required.
- Do not confuse "having a JAR on the classpath" with "a named module can directly read the entire classpath." Mixed dependencies usually require a concrete migration plan.

**Do not convert an entire project to modules just to use `jar`.** Modularization brings clearer API and dependency boundaries, but requires considering third-party libraries, reflection frameworks, test tooling, and operations.

## 17. Designing tests for module descriptors

Testing source code does not replace testing the **runtime module graph**. An API may compile and run when all classes happen to sit on the classpath, yet fail when packaged into modular JARs and placed on the module path.

Cases to test:

| Test case | Expected condition |
| --- | --- |
| Normal client calls public API | Client module has `requires`, API package has `exports` |
| Client tries to import internal type | Blocked if internal package is not exported |
| Public API exposes type from model module | `requires transitive` is used where appropriate |
| Reflection framework accesses private field | Package has proper `opens` to framework module |
| Unauthorized module attempts `setAccessible` | Access is denied by runtime rules |
| Transition from class directory to modular JAR | Descriptor remains valid and runs with `-m` |
| Dependency module is absent | Failure is caught during module resolution or runtime depending on dependency kind |
| Framework module is renamed | Qualified `opens to` is updated accurately |
| Using an automatic module JAR | Actual module name is verified, not guessed from artifact |
| Two modules contain overlapping package | Tools report issue / resolved via valid structure |
| Release distribution | Correct module path used in actual runtime environment |

**Note on unit tests:** some test engines or mocking frameworks need deep reflection into packages containing tests or classes under test. Open the exact package to the exact module performing reflection, or use appropriate test-time configuration. Avoid opening the entire module just to make all tests "pass" if the production library does not need that permission.

## 18. Common misconceptions and error table

| Misconception/Error | Truth in Java 27 | Remedy |
| --- | --- | --- |
| "Once `requires` is present, every class in that module can be imported" | Only exported packages and accessible types/members can be accessed directly | Check `exports` and public visibility |
| "A `public` class is always system-wide public API" | `public` inside an unexported package remains encapsulated between modules | Place API in an exported package |
| "`exports` allows reflection on private fields" | Does not automatically grant deep reflection | Use `opens` when genuinely needed |
| "`opens` allows importing classes normally" | `opens` is for runtime reflection only, not compile-time API access | Use `exports` for public API |
| "`open module` exports all packages" | It opens all packages for reflection, not for exporting | Explicitly export API packages |
| "`requires transitive` exports the dependency's packages" | It propagates readability, not the dependency's `exports` | The dependency must export its own API |
| "`requires static` guarantees the module is present at runtime" | It is a compile-time dependency; runtime may omit it | Use `requires` if mandatory at runtime |
| "Having a JAR on the module path means every module reads it" | Module resolution/readability follow explicit rules | Inspect the module graph |
| "Exporting an API package exports subpackages" | Packages are not exported recursively | Declare each package explicitly |
| "Module descriptors manage versions like Maven" | `requires` specifies module name only | Manage versions in build/deployment |
| "Using `--add-opens` long-term is standard practice" | Flags are workarounds/extra config that diverge from the contract | Fix module descriptor, use public API |
| "Modules require one class loader per module" | Class loading and module graph are not equivalent | Do not rely on loader assumptions |
| "Every library JAR must have `module-info.java`" | Classpath and automatic modules still have valid roles | Choose an appropriate migration path |

## 19. Module descriptor design checklist

Before releasing a modular library, answer:

1. Is the module name stable, unique, and aligned with the package namespace?
2. Which packages actually hold the public API? Are **only** those packages exported?
3. Which internal packages should stay closed, neither exported nor opened?
4. Does the public API use types from dependency modules? Is `requires transitive` needed?
5. Which dependencies are needed only at compile time? Is `requires static` truly safe at runtime?
6. Does any framework need deep reflection on a package? Can it be replaced with a public API?
7. If reflection is needed, is `opens ... to module.framework` used instead of opening everything?
8. Do tests run **on the module path** just like in production?
9. Do `jar --describe-module` and `java --describe-module` show the module graph as designed?
10. Are there split packages, unstable automatic-module names, or hard-to-resolve classpath dependencies?
11. Do build/deploy scripts supply the right modular JARs and required runtime dependencies?
12. Are old JDK internal access options from legacy guides being used instead of supported APIs?

**Remember:** `requires` specifies **which modules are read**, `exports` specifies **which packages are standard API**, and `opens` specifies **which packages allow deep reflection**. A good descriptor grants only the permissions truly needed, surfacing design boundaries and dependency errors earlier.

## Official references

- [Java Language Specification 27 — Chapter 7: Packages and Modules](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html): rules for module declarations, readability, `requires`, `exports`, and `opens`.
- [JLS 27 §7.7.1 — Dependences](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7.1): `requires`, `transitive`, and `static` dependencies.
- [JLS 27 §7.7.2 — Exported and Opened Packages](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7.2): exporting, opening, and open modules.
- [Java SE 27 API — `java.lang.Module`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): runtime module representation, `canRead`, `isExported`, `isOpen`.
- [Java SE 27 API — `ModuleDescriptor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.html): descriptors of named, open, and automatic modules.
- [Java SE 27 API — `AccessibleObject`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): checking and suppressing access checks during reflection.
- [Java SE 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--module-source-path`, `--module-path`, compiling named modules.
- [Java SE 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): launching modules via `-m`, module path, `--add-exports`, `--add-opens`.
- [Java SE 27 — `jar` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): modular JARs and `--describe-module`.
- [Oracle Migration Guide — Strong Encapsulation](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): changes to JDK internal access and migration guidance.
