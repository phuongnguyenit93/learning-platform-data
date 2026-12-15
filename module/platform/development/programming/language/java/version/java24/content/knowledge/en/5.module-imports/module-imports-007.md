# Applying Module Imports Across Multiple Modules While Preserving Encapsulation Boundaries

> **Version note (29/11/2026):** In **Java 24**, the `import module M;` declaration was **second preview** ([JEP 494](https://openjdk.org/jeps/494)); starting in **Java 25**, it became a **standard feature** ([JEP 511](https://openjdk.org/jeps/511)) and continues to apply on newer JDKs. This lesson uses **JDK 25 LTS or later** for the hands-on section. Java 24 details are retained to understand how to migrate preview code, not as a recommendation to pick a non-LTS Java 24 runtime for new projects today.

## 1. Problem Statement and Goals

Suppose a quoting service uses two libraries: `demo.catalog` manages product information and `demo.pricing` calculates prices. The `demo.app` application needs the types `Product`, `Quote`, `List`, and `Gatherers`. Without module imports, each file typically has to list every type by package:

```java
import demo.catalog.api.Product;
import demo.pricing.api.Quote;
import java.util.List;
import java.util.stream.Gatherers;
```

With Java 25 and later, you can write:

```java
import module demo.catalog;
import module demo.pricing;
import module java.base;
```

**Benefit:** concise when using many types from packages published by a module. **Boundary:** the import operation only brings type names into scope for the source file; **it does not grant extra access permissions, does not modify the module descriptor, and does not automatically load dependencies**.

After this lesson, you will be able to distinguish `import module` from `requires`, `exports`, and `opens`; build a three-named-module example; diagnose internal package access errors; resolve colliding type names; and migrate Java 24 preview examples to current JDKs.

## 2. How Are Module Imports Different from the Module System?

| Declaration / Option | Where does it live? | Role | Limits |
|---|---|---|---|
| `import module demo.catalog;` | Inside **one** `.java` source file | Allows using short names for accessible `public` types in packages published by the module, including related modules via `transitive` dependencies. | Does not make a module readable, and does not open internal packages. |
| `requires demo.catalog;` | `module-info.java` of the consuming module | Allows the current module to **read** the dependency module and participate in module resolution. | Does not automatically import short names of all types in Java files. |
| `requires transitive demo.catalog;` | `module-info.java` of an intermediate dependency module | Allows modules reading the intermediate module to **also read** the catalog module. | Does not turn unexported packages into public API. |
| `exports demo.catalog.api;` | `module-info.java` of catalog | Publishes the package containing `public` types to other modules. | Does not publish every package or `private` members. |
| `exports ... to demo.app;` | `module-info.java` of the providing module | **Qualified export** restricting the package to the named module. | Modules not listed cannot access it even with a module import. |
| `opens demo.catalog.internal to ...;` | `module-info.java` when deep reflection is needed | Opens the package for appropriate reflective mechanisms. | Does not replace `exports` for compile-time type imports and access. |
| `--module-path` | `java` / `javac` command | Supplies module locations to the compiler/runtime. | Does not automatically add every module to the root graph or alter access rights. |

The conditions for a file to use a type from another module by simple name are: **the module containing the type must be read**, **the package containing the type must be suitably exported**, **type/member access permissions must be valid**, and **the name must be brought into scope** by a module import, regular import, or another declaration per Java rules.

### Exactly What Does `import module M;` Import?

According to [Java Language Specification 25, §7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5), the declaration imports **on demand** the `public` top-level types located in:

1. Packages that module `M` **exports to the module containing the source file**.
2. Packages exported from other modules that the current module reads **due to `requires transitive` relationships arising from reading `M`**.

The import takes effect **within the exact compilation unit containing it**. If `Main.java` has `import module demo.catalog;`, another file `Helper.java` in the same package still must declare its own imports or use fully qualified names.

```java
import module java.base;

public class BaseDemo {
    public static void main(String[] args) {
        List<String> names = List.of("Mai", "Lan");
        System.out.println(names);
    }
}
```

`List` belongs to `java.util`, a package exported by `java.base`. Ordinary Java classes implicitly import `java.lang.*`, **not** all packages from `java.base`. By contrast, *compact source files* finalized in Java 25 have an implicit `java.base` module import; do not confuse that rule with ordinary classes.

## 3. Three-Module Example with Clear Boundaries

### 3.1. Project Structure

Verify the machine is running **JDK 25 or later**:

```bash
java -version
javac -version
```

Create directory `module-import-demo/` and arrange the files:

```text
module-import-demo/
├── src/
│   ├── demo.catalog/
│   │   ├── module-info.java
│   │   └── demo/catalog/
│   │       ├── api/Product.java
│   │       └── internal/ProductRules.java
│   ├── demo.pricing/
│   │   ├── module-info.java
│   │   └── demo/pricing/api/Quote.java
│   └── demo.app/
│       ├── module-info.java
│       └── demo/app/Main.java
└── out/mods/                 # created at compile time
```

Each directory directly under `src` has a name **matching the named module name** and contains its own `module-info.java`. Package names correspond to the nested directories inside. All following commands run from `module-import-demo/`.

### 3.2. `demo.catalog`: Exposing the Model While Keeping Validation Internal

**`src/demo.catalog/module-info.java`**

```java
module demo.catalog {
    exports demo.catalog.api;
}
```

**`src/demo.catalog/demo/catalog/api/Product.java`**

```java
package demo.catalog.api;

import demo.catalog.internal.ProductRules;

public record Product(String code, int quantity) {
    public Product {
        ProductRules.check(code, quantity);
    }
}
```

**`src/demo.catalog/demo/catalog/internal/ProductRules.java`**

```java
package demo.catalog.internal;

public final class ProductRules {
    private ProductRules() {}

    public static void check(String code, int quantity) {
        if (code == null || code.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid product");
        }
    }
}
```

`ProductRules` is declared `public` so code in **other packages within the same module** can call it, yet package `demo.catalog.internal` is not exported. Therefore, external modules **cannot access `ProductRules`** by adding `import module demo.catalog;` or by using its fully qualified name. This is an encapsulation property of JPMS, independent of import style.

### 3.3. `demo.pricing`: Independent Quoting API

**`src/demo.pricing/module-info.java`**

```java
module demo.pricing {
    exports demo.pricing.api;
}
```

**`src/demo.pricing/demo/pricing/api/Quote.java`**

```java
package demo.pricing.api;

public record Quote(String code, long amount) {
    public static Quote of(String code, int quantity, long unitPrice) {
        return new Quote(code, Math.multiplyExact((long) quantity, unitPrice));
    }
}
```

The pricing module does not need `requires demo.catalog` because its API takes strings and numbers rather than using the `Product` type directly. This independence lets both libraries evolve and be tested separately.

### 3.4. `demo.app`: Using **Multiple Module Imports** in the Same File

**`src/demo.app/module-info.java`**

```java
module demo.app {
    requires demo.catalog;
    requires demo.pricing;
}
```

**`src/demo.app/demo/app/Main.java`**

```java
package demo.app;

import module demo.catalog;
import module demo.pricing;
import module java.base;

public final class Main {
    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("B01", 2),
                new Product("P02", 1),
                new Product("N03", 3));

        List<List<Product>> batches = products.stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        for (List<Product> batch : batches) {
            List<Quote> quotes = batch.stream()
                    .map(p -> Quote.of(p.code(), p.quantity(), 25_000L))
                    .toList();
            System.out.println(quotes);
        }
    }
}
```

The three import declarations play these roles:

| Import | Short type names used in file | Access basis |
|---|---|---|
| `import module demo.catalog;` | `Product` | `requires demo.catalog` along with `exports demo.catalog.api` |
| `import module demo.pricing;` | `Quote` | `requires demo.pricing` along with `exports demo.pricing.api` |
| `import module java.base;` | `List`, `Gatherers` | Every module implicitly reads `java.base`; these packages are exported |

**No need for `requires java.base;` in the module descriptor:** every Java module has an implicit readability edge to `java.base`. Still, `Main.java` needs the import if it wants to use the short names `List` and `Gatherers`.

`Gatherers.windowFixed(2)` has been an **official API since Java 24** ([JEP 485](https://openjdk.org/jeps/485)), so the example also shows a JDK 25+ application utilizing valuable Java 24 capabilities. Switching from type imports to module imports **does not automatically activate** virtual thread improvements, AOT, the Class-File API, or post-quantum cryptography: those capabilities have their own APIs, configurations, and testing requirements.

### 3.5. Compiling and Running with JDK 25+

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force out/mods | Out-Null
javac --release 25 --module-source-path src -d out/mods --module demo.catalog,demo.pricing,demo.app
java --module-path out/mods --module demo.app/demo.app.Main
```

**Bash (macOS/Linux):**

```bash
mkdir -p out/mods
javac --release 25 --module-source-path src -d out/mods --module demo.catalog,demo.pricing,demo.app
java --module-path out/mods --module demo.app/demo.app.Main
```

Expected output:

```text
[Quote[code=B01, amount=50000], Quote[code=P02, amount=25000]]
[Quote[code=N03, amount=75000]]
```

`--module-source-path src` tells `javac` where to find each module's sources, while `-d out/mods` creates the compiled module directories. The run command uses `--module-path out/mods` so the runtime can locate them. With `--release 25`, the compiled target uses features **standardized in Java 25**, needing no `--enable-preview`. The runtime must support Java 25 bytecode (at least Java 25), whereas the compiling JDK can be newer as long as it still supports `--release 25`.

## 4. Code Changes That Break API Boundaries

### 4.1. Attempting to Access an Internal Package

If you add to `Main.java`:

```java
// Invalid example: do not add to the working version of Main.java.
import demo.catalog.internal.ProductRules;
```

the compiler will report that the package is not visible / not exported to `demo.app`. Writing `demo.catalog.internal.ProductRules` at the call site also fails. The `import module demo.catalog;` line cannot open an internal package.

### 4.2. Attempting to Omit `requires`

If you delete `requires demo.catalog;` from `demo.app/module-info.java` while leaving `import module demo.catalog;` in `Main.java`, module `demo.app` can no longer **read** `demo.catalog`. Depending on the compiler version, the error may mention an unreadable module or an invisible package. You must fix the **module descriptor**, not add more imports.

### 4.3. Qualified Exports Restrict Who Can Consume

If the catalog descriptor is changed as follows:

```java
module demo.catalog {
    exports demo.catalog.api to demo.pricing;
}
```

then only `demo.pricing` may import the `public` types from that API package; `demo.app` is no longer allowed to use `Product`. This holds even when the application declares `requires demo.catalog;`. If both modules need the API, design the export target list accordingly, or keep `exports demo.catalog.api;` as in the original example.

### 4.4. `opens` Does Not Replace `exports`

`opens` primarily controls runtime reflective access, typically for frameworks reading/writing members via reflection. It does not make types in that package public API for Java code in another module to import at compile time. Do not use `--add-exports` or `--add-opens` by default to circumvent module design: the sustainable solution is providing intentional APIs.

## 5. `requires transitive` and Expanded Import Scope

Suppose in a future version, `demo.pricing` exposes a public API that directly accepts or returns `Product` from `demo.catalog`. Then the pricing module can declare:

```java
module demo.pricing {
    requires transitive demo.catalog;
    exports demo.pricing.api;
}
```

An application that only has `requires demo.pricing;` can still **read** `demo.catalog` through the `requires transitive` edge. Declaring `import module demo.pricing;` can then import types from packages that `demo.catalog` exports to the application, because catalog is read via this transitive relationship.

This does **not** mean the pricing module "re-exports" an internal package that catalog has not exported. Package `demo.catalog.internal` remains closed. Nor should you mark every dependency as `transitive` just to save an `import` line; it belongs when a library's public API has a dependency that API callers need to read.

| Dependency Type | Does the app read catalog with only `requires demo.pricing`? | When to use |
|---|---|---|
| Pricing only has `requires demo.catalog;` | **No** merely because pricing reads catalog | Dependency serves only pricing's internal implementation |
| Pricing has `requires transitive demo.catalog;` | **Yes**, via implied readability | Pricing's public API exposes types/services from catalog that clients need to access |

## 6. Multiple Module Imports and Type Name Collisions

`import module` imports types on demand from **multiple packages**, so when two types share the same simple name, the compiler can report an **ambiguous reference**. An easy-to-picture historical example is `List` in `java.util` (in `java.base`) and `java.awt` (in `java.desktop`); this example illustrates name collision only and is not a recommendation to use AWT for building new applications.

There are three current ways to handle this:

1. **Prefer single-type import:** `import java.util.List;` to pick the exact desired type; this declaration takes precedence over same-named types coming only from module imports.
2. **Use package-qualified names:** `java.util.List<String>` right where confusion could arise.
3. **Avoid overly broad imports:** if only a few types are needed, import specific types or packages directly instead of importing entire large modules.

```java
import module java.base;
import module java.desktop;
import java.util.List; // selects List from the collections API

public class ChooseType {
    List<String> codes = List.of("B01", "P02");
}
```

Since Java 24's second preview, the JLS has specified that **type-import-on-demand** such as `import java.util.*;` can shadow a module import in the corresponding case. Nevertheless, when two modules have multiple colliding names, `import package.Type;` is easier to inspect. Type-name ambiguity errors are **unrelated** to `exports` or `opens` permissions, so they cannot be resolved with flags that relax module access.

## 7. Classpath, Module Path, and Library Integration Notes

**Module imports can be used in source files not belonging to a named module.** For example, a source file running in the unnamed module on the classpath in JDK 25+:

```java
// File Inspect.java; run with java Inspect.java
import module java.base;

class Inspect {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(2, 4, 6);
        System.out.println(numbers);
    }
}
```

However, when using a **custom named module** located on the module path from a classpath application, merely writing `import module demo.catalog;` might not suffice. The module must be made observable/resolved, which may require configuring `--module-path` and `--add-modules` for the root module. For true named modules, use a module descriptor and `requires` as in section 3.

Situations to be aware of:

- `import module java.se;` broadly imports Java SE APIs via the transitive dependencies of the `java.se` aggregator module, including `java.base`. In the unnamed module, `java.se` is not always in the default root set; `--add-modules java.se` may be needed. Use it only when broad import is genuinely needed, as it raises type name collision risk.
- **Automatic modules:** a regular JAR placed on the module path can become an automatic module; its name comes from `Automatic-Module-Name` in the manifest or is derived from the JAR file name. Before writing `requires` or `import module` with that name, check `jar --describe-module --file name.jar`. File-derived names can become unstable when upgrading libraries.
- **Unnamed module on the classpath:** a normal named module cannot declare `requires` on the unnamed module. To modularize incrementally, select JPMS-compatible libraries and packaging.
- **Split packages:** package collisions across named modules in the readability graph can cause module resolution to fail; adding `import module` cannot fix that organizational error.
- **Maven/Gradle:** real projects should let the build tool manage the module path, classpath, dependencies, and outputs, and then verify compile/test/run configurations. The `javac` commands in this lesson are meant to explain the mechanics.

## 8. Diagnosing and Testing on Supported JDKs

After building the three-module example from section 3, you can run:

```bash
# Validate the module path
java --module-path out/mods --validate-modules

# Observe module resolution during startup
java --show-module-resolution --module-path out/mods --module demo.app/demo.app.Main

# Inspect the application module descriptor
java --module-path out/mods --describe-module demo.app
```

| Error / Symptom | Possible Cause | Resolution |
|---|---|---|
| `import module` triggers a syntax error | Older JDK, or misconfigured Java 24 preview mode | Compile on JDK 25+ with `--release 25`; if testing JDK 24 specifically, use that exact JDK version with preview enabled. |
| `module ... not found` | Wrong module name or missing source path / module path | Check `module-info.java`, `src/<module>`, `out/mods/<module>`, and build/run commands. |
| Module not readable | Missing `requires` or appropriate `requires transitive` chain | Fix the consuming module's descriptor; do not rely on `import module`. |
| Package not visible | Not `exports`ed, or qualified export excludes the client | Design appropriate public APIs; keep internal packages genuinely internal. |
| `cannot find symbol: Product` | File missing import, typo in type/package, or module permission error | Inspect each compilation unit, imports, and descriptors. |
| `reference to List is ambiguous` | Two module imports supply types with the same simple name | Use `import java.util.List;` or a fully qualified name. |
| `UnsupportedClassVersionError` | Runtime is older than the generated bytecode version | Run `--release 25` examples with a Java 25 or newer JVM. |

**Version-by-version checks:**

- **JDK 24:** `import module` is preview under JEP 494. When you *genuinely must* test on JDK 24, compile **on JDK 24 itself** with `javac --enable-preview --release 24 ...` and run with `java --enable-preview ...`. Do not treat preview code as guaranteed stable API/syntax on other JDKs.
- **JDK 25, 26, 27:** the syntax is official; for the current example use `javac --release 25 ...` and `java ...`, **without** `--enable-preview`. Even if the compiling JDK is 27, `--release 25` targets Java 25 APIs and bytecode.
- **Projects needing Java 21 LTS support:** replace module imports with type/package imports available in Java 21 and compile with `--release 21`. Beyond syntax, also replace `Gatherers.windowFixed` because the Gatherers API only became official in Java 24.

In CI, test on the minimum runtime supported by the product; verify integration capabilities and JDK vendor patch policies. Use `jdeps`, `jar --describe-module`, and integration tests to detect undeclared dependencies, reflection issues, and incompatible service loading.

## 9. Self-Check Exercises

1. Delete `requires demo.catalog;` from the application descriptor while keeping `import module demo.catalog;` in `Main.java`. Why does it fail to compile?
2. The `ProductRules` class is `public`; why is `demo.app` still forbidden from accessing it even by its fully qualified name?
3. Why does `Main.java` need `import module java.base;` for `List` and `Gatherers`, even though `module demo.app` does not need to declare `requires java.base;`?
4. If pricing changes its public API to accept `Product`, in what situation is `requires transitive demo.catalog;` appropriate?
5. If two modules supply two types named `Result`, would you choose `import module` or `import package.Result;` to keep the code readable and unambiguous?
6. Convert `Main.java` to be Java 21 compatible: replace module imports with explicit imports and replace Gatherers with a grouping approach suitable for Java 21.

## 10. Official Documentation

- [Oracle — Module Import Declarations (Java 25)](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): official syntax, on-demand imports, and resolving colliding names.
- [Java Language Specification 25, §7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): module readability rules, package exports, transitive dependencies, and import scope.
- [Oracle — Module Import Declarations (Java 27)](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html): verifying continued applicability on current releases.
- [OpenJDK JEP 494 — Second Preview](https://openjdk.org/jeps/494): Java 24 context; **do not** use as a preview deployment guide for new projects.
- [OpenJDK JEP 511 — Final](https://openjdk.org/jeps/511): standardized feature starting in Java 25.
- [Oracle — javac (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--module`, `--release`, and module path.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): declaring and enforcing module boundaries.
- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): stable stream API since Java 24, used in the example but independent of module imports.

**Remember:** `import module` **reduces the number of import declarations** when a file uses multiple modules; encapsulation boundaries remain governed by `requires`, `exports`, Java access control, and runtime module configuration. On **JDK 25 and later**, use the official feature and test against the actual maintained JDK version.
