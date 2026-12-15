# Exported Packages and Accessible Types Available via Module Import

In Java 25, the statement `import module java.base;` lets you use types such as `List`, `Map`, `LocalDate`, or `BigDecimal` without writing multiple package-based imports. However, **not every type contained in a JDK module or JAR becomes an available simple name**. The set of types actually brought into lookup scope depends on **packages exported by the module**, type accessibility, `requires transitive` relationships, and Java's name-resolution rules.

This lesson belongs to the **Module import** chapter in the **Java 25** track (`JAVA_VERSION_JAVA25`). The focus is **“Exported Packages and Accessible Types Available via Module Import”**, based on **JEP 511 – Module Import Declarations**, finalized officially in Java 25. All main examples use Java 25 syntax **without requiring `--enable-preview`**. The content focuses on knowledge that remains useful in modern Java development; preview APIs, incubator APIs, or techniques that bypass JPMS encapsulation are not used as default solutions.

## 1. What Module Import Is, and What It Does Not Do

A `module import declaration` has the form:

```java
import module java.base;
```

It is an **import-on-demand declaration**: it brings **accessible type names** from exported packages of the module into simple-name (*simple name*) resolution within the compilation unit. For convenience, instead of writing:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
```

you can write:

```java
import module java.base;
```

Runnable Java 25 example:

```java
// ModuleImportDemo.java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        Map<String, BigDecimal> prices = Map.of(
                "apple", new BigDecimal("12500"),
                "pear", new BigDecimal("18000"));
        List<String> names = List.copyOf(prices.keySet());
        LocalDate today = LocalDate.now();
        IO.println(today + ": " + names);
    }
}
```

```bash
javac --release 25 ModuleImportDemo.java
java ModuleImportDemo
```

The date and element print order are not fixed criteria of this example; `Map.of(...)` does not guarantee iteration order. What to verify is that the program compiles without needing separate imports for `java.util`, `java.time`, or `java.math`.

**Three things to distinguish:**

| Mechanism | Primary Function | Does It Replace Another Mechanism? |
| --- | --- | --- |
| `import module M;` | Allows using short type names from exported packages and eligible transitive modules | Does not replace `requires`, does not auto-download missing libraries |
| `requires M;` in `module-info.java` | Declares a module dependency/readability for a **named module** | Does not replace importing type names in source code |
| `exports p;` in the provider module | Exposes package `p` to permitted modules | Does not automatically turn package-private types into public |
| `opens p;` | Allows reflective access under JPMS rules | Does **not** mean types in `p` are imported for direct reference |
| `--module-path`, classpath, build tool dependencies | Provides artifacts and affects module resolution | Does not automatically bring every type into source under simple names |

The right mental model: **module import is syntax for selecting type names**, whereas **JPMS defines which modules are read and which packages are accessible**.

## 2. “Exported Package” Is the First Gate

JPMS partitions libraries into **named modules**, each of which can contain multiple packages. A module's `module-info.java` file specifies which packages form its **public API at the module boundary**:

```java
// module-info.java of module com.acme.catalog
module com.acme.catalog {
    exports com.acme.catalog.api;
}
```

Suppose that module has:

```text
com.acme.catalog
├── module-info.java
└── com/acme/catalog
    ├── api
    │   ├── Product.java         (public record Product)
    │   ├── CatalogService.java  (public interface CatalogService)
    │   └── InternalMapping.java (class InternalMapping, package-private)
    └── internal
        └── JdbcCatalog.java     (public class JdbcCatalog)
```

Looking at this structure:

- `com.acme.catalog.api` has an **unqualified export** (*unqualified export*), accessible to eligible consuming modules.
- `com.acme.catalog.internal` is **not exported**, even though it contains a class declared `public`.
- `InternalMapping` has **package-private** visibility; exporting the package does not turn this class into `public`.
- `Product` and `CatalogService` are public top-level types of the exported package, so they are candidates for `import module com.acme.catalog;`.

These are two independent checks:

1. **Is the package exported to the compilation unit being compiled?**
2. **Does the top-level type in that package have sufficient accessibility?**

Only when both conditions are met can the type be referenced by simple name via module import, provided the module is also present and readable in the compilation context.

### Exports do not propagate to subpackages

`exports com.acme.catalog.api;` does not automatically export:

```text
com.acme.catalog.api.internal
com.acme.catalog.api.dto
```

Java packages have no dot-based access inheritance. If you want to export `com.acme.catalog.api.dto`, the module must declare a separate `exports` for that package. Similarly, `import module com.acme.catalog;` does not “import every package sharing the same prefix.”

### Exports differ from opening for reflection

A framework can use reflection on a package declared with `opens`, yet Java code in another module **cannot thereby directly import types** from that package.

```java
module com.acme.catalog {
    exports com.acme.catalog.api;
    opens com.acme.catalog.persistence to com.fasterxml.jackson.databind;
}
```

The block above is an **example distinguishing the two directives**, not configuration to add to every project. The `com.fasterxml.jackson.databind` module must actually exist on the module path when compiling/running the corresponding configuration. Reflective access from `opens` does not grant source-level access like `exports`.

## 3. The “Imported Type Set” Is Not the Entire Module Contents

A practical definition for a compilation unit located in consuming module `C`:

> When writing `import module M;`, the compiler considers **accessible public top-level types** in **appropriately exported packages** of `M` and modules that `M` reads along **`requires transitive`** chains. Those types become candidates when resolving simple names in source.

Conceptually:

```text
Modules considered:
  M
  + modules reachable via requires transitive chains from M

For each module X considered:
  package P must be exported to the code being compiled
  type T must be public top-level and accessible

Candidate name set = all T satisfying all conditions above
```

This is a **mental model**, not a replacement for the Java Language Specification: in practice the compiler also applies module resolution/readability, import scope, and type-name precedence/ambiguity rules.

| Declaration kind in imported module | Imported automatically by simple name? | Reason |
| --- | --- | --- |
| `public class Product` in exported package | Yes, when accessible | Public top-level class |
| `public interface CatalogService` in exported package | Yes, when accessible | Public top-level interface |
| `public record Product(...)` in exported package | Yes, when accessible | A record is a kind of class |
| `public enum Status` in exported package | Yes, when accessible | An enum is a kind of class |
| `public @interface Marker` in exported package | Yes, when accessible | An annotation interface is a kind of interface |
| `class InternalMapping` package-private | No | Lacks public top-level accessibility |
| `public class JdbcCatalog` in unexported package | No | Public class does not cross module boundary |
| `public static class Nested` inside `ProductTypes` | **Not directly as `Nested`** | Module import targets top-level types |
| `static final int MAX = 10` | No | Module import is not static import |
| Method `parse(...)` or field `value` | No | Not a top-level type |

If `Map` is imported from `java.base`, you can write `Map.Entry` to reference the public nested interface `Entry`. However, `import module java.base;` alone **does not** automatically import the simple name `Entry`:

```java
// NestedTypes.java
import module java.base;

public class NestedTypes {
    public static void main(String[] args) {
        Map.Entry<String, Integer> entry = Map.entry("A", 1);
        IO.println(entry);
    }
}
```

If you want to use `Entry` directly, you need a separate explicit type import such as `import java.util.Map.Entry;`, when valid and non-conflicting. Likewise, to call the static method `emptyList()` by simple name, you must use `import static java.util.Collections.emptyList;`, not module import.

## 4. The `requires transitive` Rule Expands the Type Set

An important difference between `import module` and `import p.*;` is that **module import also considers transitive dependency modules exposed via `requires transitive`**.

For example, the `java.sql` module requires access to several API modules with transitive relationships, including `java.xml`. Therefore:

```java
// SqlAndXmlTypes.java
import module java.sql;

public class SqlAndXmlTypes {
    // Connection belongs to java.sql.
    private Connection connection;

    // Document belongs to org.w3c.dom, exported from java.xml;
    // java.xml is in the relevant requires transitive chain.
    private Document document;

    public static void main(String[] args) {
        IO.println("Checking type names, no database connection opened.");
    }
}
```

Run:

```bash
javac --release 25 SqlAndXmlTypes.java
java SqlAndXmlTypes
```

This example demonstrates **type-name coverage**; it does not open a SQL connection, parse XML, or require a database. `java.sql` provides `Connection`, while `Document` comes from module `java.xml` via the transitive relationship. The actual module set should be verified against the JDK 25 in use if building automated analysis tools.

### Why consider only `requires transitive`?

In JPMS, `requires transitive X;` expresses that the module's API requires `X` as a **dependency that must propagate** to modules reading it. By contrast, a plain `requires X;` typically describes a direct dependency that consuming modules do not automatically inherit at the API level.

Illustrative model:

```mermaid
flowchart LR
    APP["consumer: import module M"] --> M["module M"]
    M -->|"requires transitive"| API["module API"]
    M -.->|"regular requires"| IMPL["module Implementation"]
    API -->|"requires transitive"| BASE["module Base API"]
    M --> A["Exported public types of M"]
    API --> B["Exported public types of API"]
    BASE --> C["Exported public types of Base API"]
    IMPL -.-> D["Not included merely from regular M requires"]
```

Do not infer that all modules on `--module-path`, or all modules that `M` reads with any kind of `requires`, are automatically imported. This rule avoids accidentally pulling into source the type names of implementation dependencies that are not part of the API the provider intends to expose.

### Is `requires transitive` the same as `exports`?

**No.** The two directives perform two different jobs:

- `exports p;` exposes **the module's own package**.
- `requires transitive X;` expresses an API dependency on **another module** and lets readability propagate under JPMS.

For a type in `X` to be consumed, its package **must still be exported to the access site**, and the type **must still be public**. `requires transitive` does not turn a closed `internal` package into an API.

## 5. Qualified Exports

JPMS allows a module to export a package only to **specific named modules**:

```java
module com.acme.catalog {
    exports com.acme.catalog.api;
    exports com.acme.catalog.spi to com.acme.checkout;
}
```

Then:

- For module `com.acme.checkout`, which can read `com.acme.catalog`, public top-level types in `com.acme.catalog.api` **and** `com.acme.catalog.spi` are conditionally accessible.
- For module `com.acme.reporting`, package `com.acme.catalog.spi` is **not exported to it**, so `import module com.acme.catalog;` does not allow using types in that package.
- For code on the classpath belonging to the **unnamed module**, it cannot claim the export granted specifically to `com.acme.checkout` simply by writing the import statement.

This explains why **two compilation units both writing `import module com.acme.catalog;` can still see different sets of types**: access is decided at the module boundary, not solely by the name on the import line.

Qualified exports can be useful for **SPIs or integrations between trusted named modules**, but should not be overused to expose internal implementation classes. If many modules need the same API, consider designing a more stable public API package.

## 6. Importing Names and Module Readability Are Two Separate Layers

In a **named module** wanting to use the API of `com.acme.catalog`, typically both are needed:

```java
// src/com.acme.checkout/module-info.java
module com.acme.checkout {
    requires com.acme.catalog;
}
```

and:

```java
// src/com.acme.checkout/com/acme/checkout/Main.java
package com.acme.checkout;

import module com.acme.catalog;

public class Main {
    public static void main(String[] args) {
        Product product = new Product("SKU-001", 8);
        System.out.println(product);
    }
}
```

Suppose the provider module has:

```java
// src/com.acme.catalog/module-info.java
module com.acme.catalog {
    exports com.acme.catalog.api;
}
```

```java
// src/com.acme.catalog/com/acme/catalog/api/Product.java
package com.acme.catalog.api;

public record Product(String sku, int stock) {
    public Product {
        if (sku == null || sku.isBlank() || stock < 0) {
            throw new IllegalArgumentException("Invalid Product");
        }
    }
}
```

With a **multi-module source layout** as in the example:

```text
src/
  com.acme.catalog/
    module-info.java
    com/acme/catalog/api/Product.java
  com.acme.checkout/
    module-info.java
    com/acme/checkout/Main.java
```

you can practice with JDK 25:

```bash
javac --release 25 --module-source-path src -d out \
    -m com.acme.catalog,com.acme.checkout
java --module-path out -m com.acme.checkout/com.acme.checkout.Main
```

Expected output:

```text
Product[sku=SKU-001, stock=8]
```

The example cleanly separates:

1. **catalog's `module-info.java`** decides that package `api` is exported.
2. **checkout's `module-info.java`** decides that checkout can read catalog.
3. **`import module com.acme.catalog;`** brings accessible top-level types (including `Product`) into simple-name scope in `Main.java`.

Merely writing `import module com.acme.catalog;` **without having the required JAR/source module** on the build path is insufficient. In named JPMS projects, declaring appropriate `requires` remains the way to manage module dependencies; import syntax is not a way to bypass module encapsulation.

### What if using the classpath instead of named modules?

Code in the **unnamed module** (classpath) has different readability and module-resolution rules than code in a named module. You can still use module imports for JDK modules that have been resolved and are accessible. However, do not assume module import will locate every third-party module:

- The library must be present on the classpath or module path according to the build.
- The referenced module must be **observable/resolved**, with `--add-modules` options when a specific scenario requires it.
- A JAR on the classpath **does not become a named module with an arbitrary name** so that you can write `import module com.some.library;`.
- Automatic modules have different export/package properties from explicit named modules; do not rely on a JAR's inferred name as a stable API.

In a Spring Boot application not using JPMS named modules, standard package imports remain the simple, clear choice. `import module java.base;` can be handy in utilities or tests; there is no need to convert an entire codebase to JPMS just to use the new syntax.

## 7. Two Types with the Same Simple Name: How Java Resolves Them

`import module` is **on-demand**. If two modules both expose types with the same simple name, an insufficiently qualified reference can cause a compile error.

Example `java.util.List` (from `java.base`) and `java.awt.List` (from `java.desktop`):

```java
// AmbiguousList.java — intentionally invalid.
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List values; // ERROR: List could be java.util.List or java.awt.List.
}
```

**Approach 1: add a single-type import to choose the right type.**

```java
// ResolvedList.java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedList {
    List<String> values = List.of("A", "B");
}
```

**Approach 2: use the fully qualified name at the exact site.**

```java
import module java.base;
import module java.desktop;

public class ExplicitNames {
    java.util.List<String> names = java.util.List.of("A");
    java.awt.List uiList = new java.awt.List();
}
```

The second example carries a dependency on the `java.desktop` module, suitable only on a JDK/runtime image that includes that module. In headless/minimal runtime applications, avoid importing `java.desktop` unless UI APIs are genuinely needed.

### Precedence does not mean module import “overrides” older imports

Name groups are resolved by Java according to JLS rules, in which:

| Style | Meaning during name resolution |
| --- | --- |
| Type declared in the same compilation unit or enclosing scope | Can shadow imported type names according to scope rules |
| `import java.util.List;` | Single-type import designating the exact type |
| `import java.util.*;` | Package-on-demand; multiple types may share names |
| `import module java.base;` | Module-on-demand, broader across multiple packages |
| `java.util.List` | Explicit fully qualified name at point of use |

Prefer explicit imports for important types or those prone to ambiguity. **Do not rely on the order of two `import module` lines to decide which type “wins”**; reordering them does not resolve conflicts.

### Importing does not expose data or make state public

Module import brings **type names** into the compiler's scope; it does not change:

- Access modifiers of fields, methods, and constructors inside those types;
- Exported package / qualified export conditions;
- Runtime reflection or security policies;
- Linking/module-resolution requirements of the application.

An imported `public` type can still have a `private` constructor or inaccessible APIs; calling such constructors/members remains invalid.

## 8. Using Module Import with Java 25 Compact Source Files

Java 25 also finalized **compact source files** under JEP 512. A compact source file automatically has import-on-demand for public top-level types from packages exported by `java.base`, so you normally **do not need** to add `import module java.base;`.

```java
// BaseOnly.java (compact source file)
void main() {
    List<String> names = List.of("An", "Bình", "Chi");
    names.stream().forEach(IO::println);
}
```

```bash
java BaseOnly.java
```

To also use APIs from the `java.net.http` module, write an explicit module import:

```java
// HttpRequestPreview.java — does not send an actual HTTP request.
import module java.net.http;

void main() {
    URI uri = URI.create("https://example.org/catalog");
    HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .build();
    IO.println(request.uri());
}
```

```bash
java HttpRequestPreview.java
```

The filename in the example is just a convenient name, **not a preview feature**: both compact source files and module imports are final in JDK 25. If the name seems misleading, you can name it `HttpRequestDemo.java`. Here `URI` belongs to `java.base`, `HttpRequest` belongs to `java.net.http`, and `IO` belongs to `java.lang`; the program only builds an `HttpRequest` without accessing the network.

**Do not confuse this with `import module java.base;` in an ordinary Java file.** When writing an ordinary compilation unit containing `public class ...`, Java only imports `java.lang.*` automatically under the traditional mechanism. `List`/`LocalDate` will not appear automatically unless you declare the appropriate import.

## 9. How to Inspect Package Exports and Module Dependencies Yourself

To know what a module in JDK 25 actually exports, do not guess from JAR names. You can use JDK tools:

```bash
java --version
java --list-modules
java --describe-module java.base
java --describe-module java.sql
java --describe-module java.net.http
```

Inspect the output:

- Lines with `exports ...` indicate public packages from that module.
- Lines with `requires ... transitive` indicate API dependency relationships that can propagate.
- Packages listed only under `contains ...` or without corresponding exports do not automatically become public APIs for other modules to import.
- If a module has qualified exports, authorized targets appear alongside the target module directive.

For a JPMS JAR:

```bash
jar --describe-module --file path/to/catalog.jar
```

This command is illustrative; replace `path/to/catalog.jar` with an actual file. Explicit and automatic modules have different characteristics. If the application uses modular JARs with `module-info.class`, this is a useful way to inspect the **actually packaged artifact** rather than source code alone.

### Compiler-first checklist

When unsure whether a type is imported, ask in order:

1. **Which JDK is being used?** `javac --version` must be JDK 25+ supporting the finalized feature; `--release 21` does not permit Java 25 syntax.
2. **Is the module observable/resolved?** Check the module path, `requires`, launcher, and relevant configuration options.
3. **Is the package `exports`-ed?** If qualified, is it exported to the current module?
4. **Is the type `public` and a top-level type?** Nested types require a qualifier or separate explicit import.
5. **Are there colliding names?** Check other on-demand imports and types in the current scope.
6. **Is the error on the type or on a member?** Being able to import a class does not grant access to call every constructor/method of that class.

Answering these six questions usually pinpoints the exact cause without needing encapsulation-bypassing options like `--add-exports` in production.

## 10. When Is Module Import Worth Using?

Module import is a **design choice regarding source readability**, not a requirement merely because you are running Java 25.

| Context | Appropriate Choice | Reason |
| --- | --- | --- |
| Short example illustrating multiple APIs in `java.base` | `import module java.base;` | Reduces boilerplate, keeps focus on the lesson |
| Java 25 compact source file using only `java.base` | Can omit the import | Compact compilation unit already has auto-import |
| CLI using JDBC and XML | `import module java.sql;` when readable | Covers exported types and relevant transitive dependency APIs |
| JPMS project with clear module APIs | Combine `requires` and `import module` if helpful | Does not blur export/readability boundaries |
| Large codebase with many colliding type names | Single-type imports / qualified names | Controls ambiguity, accurate reviews |
| Public library wanting to limit dependency surface | Import only what is needed, explicit `module-info` | Focuses on API contract and compatibility |
| Spring Boot app not modularized with JPMS | Can still use regular package imports | No need to adopt JPMS to write clean code |

A very broad module import can make it harder for reviewers to tell which package a type comes from, especially when APIs share names across multiple modules. Team conventions should balance **conciseness** and **traceability of type origins**. IDEs may suggest automatically adding explicit imports on conflict; inspect the actual diff rather than judging solely by line count.

### Combining with build tools

When upgrading a project to Java 25:

- Select a **JDK 25 toolchain** and configure compiler `--release 25` if the project decides to raise its source/bytecode target.
- Verify that Maven/Gradle dependency libraries and plugins support Java 25.
- With JPMS, keep `module-info.java` and the module path accurate; do not use the new import line as a substitute for the module descriptor.
- Verify that static analysis, code formatters, IDEs, and annotation processors can parse `import module` syntax.
- Run unit/integration tests after import changes, especially where generated sources or colliding simple names exist.

This feature does not speed up the application merely by shortening import lines: imports primarily affect **source resolution during compilation**. Concrete measurements are needed if any other build-speed claim is made.

## 11. Common Errors and Diagnostics

| Message / Symptom | Possible Cause | Inspection Step |
| --- | --- | --- |
| Compiler does not understand `import module ...;` | Older JDK/compiler target not supporting JEP 511 final | Check `javac --version`, configure `--release 25` |
| `module not found` | Missing module/JAR, module path, or incorrect resolution | Check `--module-path`, `--add-modules` if applicable |
| `package ... is not visible` | Package not exported, qualified export targets another module, or lacking readability | Inspect `module-info.java` / `java --describe-module` |
| `cannot find symbol` for a specific type | Not public, package not exported, nested type, or wrong module imported | Use fully qualified name, check modifiers and owning module |
| `reference to List is ambiguous` | Multiple types share the simple name from on-demand imports | Add `import java.util.List;` |
| Type imported, but constructor cannot be called | Constructor/member is private, package-private, or inaccessible protected | Check the member's access modifier |
| `opens` declared, yet import still fails to compile | Reflection differs from compile-time accessibility | `exports` is the directive for source access |
| Works on JDK 25, fails on JDK 21 | Module import became official in 25 | Lower source target or do not use the new syntax |
| Unnamed module code sees fewer APIs than expected | Modules not resolved, unlike ordinary classpath packages | Check module resolution and launcher |
| Types in transitive dependency do not appear | Regular `requires`, invalid export, or non-public API | Inspect `requires transitive` chain and exports |

**Do not resolve unexported-package errors by adding `--add-exports` or `--add-opens` wholesale without reviewing the design.** Those options exist for specific compatibility/migration situations, whereas a well-designed library should rely on exported public APIs rather than internal implementation packages.

## 12. Hands-On Practice: Accurately Predicting Usable Types

### Exercise A — Checking exported types of `java.base`

Create `BaseExports.java`:

```java
import module java.base;

public class BaseExports {
    public static void main(String[] args) {
        List<String> cities = List.of("Hà Nội", "Huế", "Đà Nẵng");
        LocalDate day = LocalDate.of(2026, 11, 27);
        IO.println(day + " -> " + cities.size());
    }
}
```

Run with JDK 25. Then successively replace `List` with `java.util.List`, remove the module import line, and add `import java.util.List;` and `import java.time.LocalDate;`. Record each step's impact on compilation.

**Question:** why is `String` still recognized when all imports are removed, whereas `List` and `LocalDate` are not?

### Exercise B — Distinguishing exported public, unexported, and package-private

Create two named modules `com.acme.catalog` and `com.acme.checkout` as in Section 6. In catalog, create:

```java
// com.acme.catalog.api.PublicItem.java
package com.acme.catalog.api;
public record PublicItem(String sku) {}
```

```java
// com.acme.catalog.api.HiddenItem.java
package com.acme.catalog.api;
record HiddenItem(String sku) {} // package-private
```

```java
// com.acme.catalog.internal.Secret.java
package com.acme.catalog.internal;
public record Secret(String value) {}
```

With `exports com.acme.catalog.api;` and `import module com.acme.catalog;` in checkout, predict and then verify:

- `PublicItem` can be used by simple name.
- `HiddenItem` cannot be used from another module because it is not public.
- `Secret` cannot be used because package `internal` is not exported, even though the record is `public`.

Try adding `exports com.acme.catalog.internal;` on a practice branch to observe the difference, then **restore proper encapsulation**. This exercise illustrates the principle, not a recommendation to expose `internal` in real products.

### Exercise C — Transitive imports and collisions

1. Compile `SqlAndXmlTypes.java` from Section 4; explain why `Document` can be recognized when importing module `java.sql`.
2. Use `java --describe-module java.sql` to find the relevant `requires transitive` relationships.
3. Create an example importing `java.base` and `java.desktop` and intentionally reference `List` to observe the ambiguity error.
4. Fix it with `import java.util.List;` and with a fully qualified name. Explain why **reordering the import lines** is not a solution.
5. Compare `import module java.sql;` with `import java.sql.*;`: point out a type from `java.xml` that the package import form does not bring in automatically.

### Result recording template

| Test Case | Prediction Before Running | `javac` Result | Reason |
| --- | --- | --- | --- |
| A1: `List` after `import module java.base;` | Not filled | Not run | Not recorded |
| A2: `LocalDate` without import | Not filled | Not run | Not recorded |
| B1: `PublicItem` exported + public | Not filled | Not run | Not recorded |
| B2: `HiddenItem` exported + package-private | Not filled | Not run | Not recorded |
| B3: `Secret` public but package closed | Not filled | Not run | Not recorded |
| C1: `Document` via `java.sql` import | Not filled | Not run | Not recorded |
| C2: two `List` types colliding | Not filled | Not run | Not recorded |

**Completion criteria:** Learners can predict whether a type is imported based on **considered module → matching package export → public top-level type → name resolution**, rather than looking only at the package path or the `public` keyword. Learners can also explain when `requires` is needed, why `requires transitive` affects the type set, and how to fix import ambiguity without breaking JPMS encapsulation.

## 13. Official References

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): design, semantics, and official status in Java 25.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): examples and interaction with module exports.
- [JLS Java SE 25 — §7.5 Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5): precedence, scope, and module import rules.
- [JLS Java SE 25 — §7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `exports`, and qualified exports.
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261): module resolution, readability, and encapsulation foundations still in effect in Java 25.
- [JDK 25 Tool Documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--describe-module`, module path, and operational options.

**Conclusion:** `import module M;` in Java 25 does not mean “import everything inside module M.” It brings into simple-name scope **accessible public top-level types from exported packages** of the selected module and eligible modules along its `requires transitive` chain. `exports`, qualified exports, readability, and name-resolution rules still govern what is actually usable. Understanding this boundary keeps Java 25 code shorter **while preserving encapsulation and module API contracts**.
