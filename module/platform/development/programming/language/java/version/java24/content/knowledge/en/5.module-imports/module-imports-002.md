# `import module` Syntax and Scope of Exported Packages

> **Chapter:** Module Imports  
> **Learning Module:** `JAVA_VERSION_JAVA24` — choosing Java features on modern JDKs, distinguishing standard APIs from version-dependent mechanisms, and evaluating upgrade impact.  
> **Knowledge Milestone:** 29/11/2026. **Module Import Declarations have been standard syntax since Java 25** (JEP 511), following the *Second Preview* round in Java 24 (JEP 494). This lesson prioritizes syntax and rules still applicable on Java 25–27; Java 24 is mentioned only to explain compilation and migration of legacy code.

## 1. What Problem Does `import module` Solve?

A Java library often provides multiple packages. When using types located across several packages of the same module, source code must list multiple `import` statements:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Stream;
import java.util.stream.Collectors;
```

With Java 25+, you can write concisely:

```java
import module java.base;
```

The `java.base` module exports the packages `java.util`, `java.util.function`, and `java.util.stream`, so public types within them can be referenced by their short names. This notation is especially helpful for examples, small utilities, programs working across many packages of a single module, and source files using standard Java 24 APIs such as **Stream Gatherers** or the **Class-File API**.

However, **`import module` is a source-level declaration for type name resolution**—not a command to load every class into RAM, does not automatically open access to internal packages, and does not replace module dependency configuration. Nor does a program using many modules automatically become more readable by importing all of them with `import module`.

### 1.1. Status Across JDK Releases

| Java Version | JEP | Status of `import module` | Impact on Source Code |
|---|---|---|---|
| Java 23 | [JEP 476](https://openjdk.org/jeps/476) | First Preview | Usable only under Java 23's preview process. |
| Java 24 | [JEP 494](https://openjdk.org/jeps/494) | **Second Preview** | Requires enabling `--enable-preview` with the Java 24 compiler/runtime; package import precedence rules and full Java SE import via `java.se` were added in this round. |
| **Java 25 and later** | [JEP 511](https://openjdk.org/jeps/511) | **Standard, specified in JLS §7.5.5** | Using `import module` no longer requires `--enable-preview` for this feature; module readability and colliding type names still need to be addressed. |

If an application still has a Java 24 baseline, treat it as a **preview dependency of an older version**. For newly developed code, prefer a supported JDK version and the standardized Java 25+ syntax rather than building new deployment pipelines on Java 24 preview.

## 2. Syntax and Three Commonly Confused Concepts

The declaration has the form:

```java
import module <module.name>;
```

Valid examples:

```java
import module java.base;
import module java.sql;
import module java.xml;
```

`<module.name>` must be a **module name readable** from the current module (recognized by JPMS), such as `java.base`, rather than a package name, directory, or arbitrary JAR file name.

| Syntax | Scope | What It Does **Not** Do |
|---|---|---|
| `import java.util.List;` | Imports a specific type, allowing the short name `List`. | Does not import the remaining types in `java.util`. |
| `import java.util.*;` | Imports accessible types in the `java.util` package on demand. | Does not automatically expand to `java.util.stream` or `java.util.function`; `*` does not traverse subpackages. |
| `import module java.base;` | Imports public types on demand from **all suitably exported packages** of `java.base` (and transitive public parts per the rules below). | Does not import hidden packages, does not import `static` methods/fields, and does not grant additional module read permissions. |
| `requires java.sql;` in `module-info.java` | Declares **dependency/readability** of a named module. | Does not make `Connection` a short name in Java files; an `import` or fully qualified name is still needed. |
| `exports com.acme.api;` in `module-info.java` | Allows other modules to access `public` types of the exported package. | Does not automatically add imports to consuming module source code. |
| `opens com.acme.internal;` in `module-info.java` | Grants deep reflective access according to JPMS rules. | Not equivalent to `exports` for allowing external source code to use those types directly. |

### 2.1. Exactly Which Types Are Imported?

According to the Java Language Specification (JLS) §7.5.5, `import module M;` imports **on demand** the **top-level classes and interfaces with `public` access** located in:

1. Packages that module `M` **exports to the current module**.
2. Suitably exported packages from modules that the current module reads **by virtue of reading `M`** through **`requires transitive`** dependency chains.

`public` enums, records, and annotation interfaces also count as Java class/interface kinds. Conversely, package-private types, non-exported packages, packages that are only `opens`, as well as `static` members/fields/methods do not become directly usable names solely from a module import declaration.

Example:

```java
import module java.base;

class Example {
    // List is a public interface in java.util, exported by java.base.
    List<String> items = List.of("Java", "Stream");

    void demo() {
        // Using class name Collections because the class is imported:
        var empty = Collections.emptyList();

        // Cannot write just emptyList() without import static:
        // var broken = emptyList();  // cannot find symbol
    }
}
```

If you want to write `emptyList()` directly, you need `import static java.util.Collections.emptyList;` or another valid reference. When using a fully qualified dotted type name such as `java.util.List`, the import itself is unnecessary.

### 2.2. Scope of Imported Names: Only Within the Compilation Unit

An `import module` takes effect within the **compilation unit containing that declaration**: typically the exact `.java` file in use. A declaration in `A.java` does not automatically make `List` a short name in `B.java`, even if both files are in the same package.

```java
// A.java
import module java.base;
class A {
    List<String> names;
}
```

```java
// B.java — a different compilation unit
class B {
    java.util.List<String> names; // using fully qualified name, so still valid
}
```

`B.java` can add `import module java.base;` or `import java.util.List;` if it wants to use the short name `List`. Module import declarations may also appear in certain special compilation units such as `module-info.java` and `package-info.java`, while still obeying import and readability semantics.

## 3. Exported Packages Determine `import module` Scope

### 3.1. Public `exports`, `exports ... to`, and `opens`

Consider an illustrative model (hypothetical modules/packages defined by a project):

```java
// module-info.java of module shop.api
module shop.api {
    exports shop.api;
    exports shop.partner to shop.client;
    opens shop.runtime;

    requires transitive shop.model;
    requires shop.impl;
}
```

```java
// module-info.java of module shop.client
module shop.client {
    requires shop.api;
}
```

Suppose `shop.model` exports package `shop.model`, and `shop.impl` exports `shop.impl`. In a Java file belonging to module `shop.client`:

```java
package shop.client;
import module shop.api;

// Public type names from shop.api, shop.partner, and shop.model
// can be resolved by short name if there are no name collisions.
```

| Package in the Model | Mechanism in `shop.api` | Included in `import module shop.api` from `shop.client`? |
|---|---|---|
| `shop.api` | `exports shop.api;` | **Yes**, for `public` top-level types. |
| `shop.partner` | `exports shop.partner to shop.client;` | **Yes**, because the importing module is the permitted target. |
| `shop.runtime` | `opens shop.runtime;` | **No**, because `opens` is not `exports`. |
| `shop.model` | Comes from `requires transitive shop.model;` and the sub-module exports that package | **Yes**, due to transitive dependency. |
| `shop.impl` | Only `requires shop.impl;` | **Not imported by the module import above**, because a regular dependency does not automatically propagate readability/type names to `shop.client`. |
| Private unexported package of `shop.api` | Not listed in `exports` | **No**, even if it contains `public` classes. |

The ability to import package `shop.partner` **depends on the target module**: another module not listed in `to shop.client` will not import those types merely by adding `import module shop.api;`. Do not work around this with `--add-exports` in production code, as doing so relies on breaking library encapsulation boundaries.

### 3.2. Why Does `requires transitive` Expand Import Scope?

Given the graph:

```mermaid
flowchart LR
    CLIENT["shop.client"] -->|"requires"| API["shop.api"]
    API -->|"requires transitive"| MODEL["shop.model"]
    API -->|"requires"| IMPL["shop.impl"]
    API -->|"exports"| PUB["shop.api (package)"]
    API -->|"exports ... to shop.client"| PART["shop.partner (package)"]
    MODEL -->|"exports"| TYPES["shop.model (package)"]
```

When module `shop.client` **reads** `shop.api`, `shop.api`'s `requires transitive` dependency causes `shop.client` to also read `shop.model`. Consequently, suitably exported packages of `shop.model` are also within the scope of `import module shop.api`. With only `requires shop.impl`, `shop.client` has no readability on `shop.impl` via this branch.

Note: `requires transitive` can propagate across multiple layers, but it does **not** mean "import the entire dependency tree". At each step, module readability, package exports, qualified export targets, and type accessibility must still hold.

## 4. Practical Examples with Standard Java Modules

### 4.1. `java.base`: Using Stream Gatherers and Collections Without Listing Packages

File `BaseImportDemo.java`:

```java
import module java.base;

public class BaseImportDemo {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(batches);
        // [[1, 2], [3, 4], [5]]
    }
}
```

`List` comes from `java.util`, while `Stream` and `Gatherers` come from `java.util.stream`. Both packages are exported by `java.base`, so short names can be used. `Stream Gatherers` is a **standard API starting in JDK 24**, so this example needs no preview flags to use Gatherers when running on Java 25+.

On **JDK 25 or newer**:

```bash
javac --release 25 BaseImportDemo.java
java BaseImportDemo
```

If you are **studying Java 24 specifically with JDK 24**, module import syntax was still a preview feature then:

```bash
javac --enable-preview --release 24 BaseImportDemo.java
java --enable-preview BaseImportDemo
```

Do not assume that passing `--release 24` to a Java 25/27 `javac` will re-enable Java 24 previews: **`--enable-preview` only applies to the release of the compiler currently running**. When migrating code to JDK 25+, compile with the new release target and remove preview flags if the program no longer uses other preview features.

### 4.2. `java.sql`: Including Packages from Indirectly Readable Modules

The `java.sql` module exports the `java.sql` package and declares transitive dependencies on modules such as `java.logging` and `java.xml`. Thus a single `import module java.sql;` makes the following names available:

| Type | Source Package | Why Available? |
|---|---|---|
| `Connection` | `java.sql` | Exported directly by `java.sql`. |
| `Logger` | `java.util.logging` | `java.logging` is read by `java.sql` via `requires transitive`; the package is exported. |
| `Document` | `org.w3c.dom` | `java.xml` is read via `requires transitive`; the package is exported. |

File `SqlImportsDemo.java`:

```java
import module java.sql;

public class SqlImportsDemo {
    Connection connection;
    Logger logger;
    Document document;

    public static void main(String[] args) {
        System.out.println("All three type names are accessible");
    }
}
```

```bash
javac --release 25 SqlImportsDemo.java
java SqlImportsDemo
```

This example verifies **compile-time type name resolution**; it does not create a JDBC connection. Accessing a real database still requires a JDBC driver, URL, credentials, resource management, and appropriate module/classpath configuration.

### 4.3. `java.se`: Aggregator Module That Exports No Packages Directly

The `java.se` module acts as an **aggregator**: it exports no packages itself, but has `requires transitive` dependencies on Java SE modules, including `java.base` starting in JDK 24. Therefore:

```java
import module java.se;

public class SeImportDemo {
    XPathFactory factory = XPathFactory.newInstance();
}
```

Allows referencing `XPathFactory` from package `javax.xml.xpath` of the `java.xml` module. For programs **without `module-info.java` (unnamed module)**, `java.se` is **not part of the default root module group**. Therefore, commands may need `--add-modules`:

```bash
javac --release 25 --add-modules java.se SeImportDemo.java
```

If an application runs from the classpath and needs the corresponding modules resolved at runtime, use appropriate module configuration such as `java --add-modules java.se ...`. Shorter syntax does not eliminate module resolution requirements.

**Do not use `import module java.se;` as a default for every large file**: it widens the candidate type set, increases the risk of name collisions (`List`, `Label`, `Element`, ...), and makes it harder for readers to tell which package a type comes from.

## 5. Colliding Type Names: Precedence Rules and Remedies

Module imports operate **on demand**, so importing a broad module does not necessarily cause an immediate error. An error occurs when referencing a **simple name that cannot be uniquely resolved**.

### 5.1. `List` Conflict Example

The `AmbiguousList.java` file below intentionally triggers a compile-time error on Java 25+:

```java
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List value;
}
```

`java.base` exports `java.util.List` (an interface), while `java.desktop` exports `java.awt.List` (a class). Because both share the name `List`, the compiler cannot tell which type is intended.

**Fix using a single-type import**:

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class AmbiguousList {
    List<String> names = List.of("A", "B");
    java.awt.List awtList = new java.awt.List();
}
```

`import java.util.List;` takes precedence over the `List` names brought in by module imports. If both types are needed, using the fully qualified name for the second type is clear to read.

### 5.2. Name Collisions Can Happen Even Within One Module

`import module java.desktop;` imports `Element` from both `javax.swing.text.Element` and `javax.swing.text.html.parser.Element`. Writing just `Element` causes the compiler to report ambiguity. This is not a bug where "module import doesn't work," but rather two different exported `public` types sharing the **same simple name**.

Another example when importing `java.base` and `java.desktop`: `Label` can refer to `java.lang.classfile.Label` (from the Class-File API standardized in JDK 24) or `java.awt.Label`. You must explicitly import the desired type or use its fully qualified name.

### 5.3. Precedence Order When Multiple Types Share a Name

According to JLS §6.4.1 and §7.5:

| Name Source | Relationship to `import module` | Resolution Guidance |
|---|---|---|
| Top-level type in the same package or type in a closer enclosing scope | May shadow module-imported names according to scope/shadowing rules. | Verify the actual type the compiler selects; write a qualified name when needed. |
| `import java.util.List;` | Single-type import shadows the name `List` from module imports. | **Recommended** when you need to choose one type decisively. |
| `import java.util.*;` | Type-import-on-demand can shadow a matching name from a module import. | Useful when clearly prioritizing one package; avoid importing multiple conflicting wildcard packages. |
| `import static SomeType.*;` | Static-import-on-demand for **static member types** also has rules shadowing colliding names from module imports. | Review name clarity and choose a single-type import when needed. |
| Implicit `java.lang.*` in an ordinary Java file | Types in `java.lang` take precedence under import-on-demand rules over colliding types from module imports. | Do not assume `import module` will override the meaning of familiar `java.lang` names. |
| Two `import module` statements bringing in two different types with the same name | There is no "whichever module is declared later wins" rule. | Add a specific import or use a fully qualified name. |

Repeating `import module java.base;` twice does not import additional types: duplicate module import declarations are redundant and treated as a single import.

## 6. `import module` and `requires` in a Real JPMS Project

**Core distinction:** `requires` controls **module readability**; `import module` allows using **short type names** from an already-readable module. If your named module cannot yet read `M`, adding `import module M;` **does not automatically create a dependency**. The JLS requires the imported module to be readable by the current module; otherwise, it is a compile-time error.

Example directory layout:

```text
src/
  com.example.report/
    module-info.java
    com/example/report/App.java
```

File `src/com.example.report/module-info.java`:

```java
module com.example.report {
    requires java.sql;
}
```

File `src/com.example.report/com/example/report/App.java`:

```java
package com.example.report;

import module java.sql;

public class App {
    Connection database;
    Logger log;
    Document xml;

    public static void main(String[] args) {
        System.out.println("Named module can read java.sql");
    }
}
```

Compile and run on JDK 25+ (commands run from the directory containing `src`):

```bash
javac --release 25 -d mods/com.example.report \
  src/com.example.report/module-info.java \
  src/com.example.report/com/example/report/App.java

java --module-path mods -m com.example.report/com.example.report.App
```

This is a modular project: `requires java.sql;` in `module-info.java` establishes readability, and then `import module java.sql;` turns `Connection`, `Logger`, and `Document` into short names according to the respective exports and transitive dependencies.

If using PowerShell, enter the `javac` command on **one line** or use the shell's line-continuation character; the `\` character above illustrates POSIX shell line continuation. You can inspect the module graph and exported packages on your active runtime with:

```bash
java --describe-module java.sql
java --describe-module java.base
java --list-modules
```

For third-party library modules outside the JDK, specify `--module-path` properly at compile time and runtime; if the program runs in the unnamed module and an external module is not a root module, `--add-modules module.name` may be needed. Do not use `--add-exports` to treat internal packages as public API.

## 7. Selecting the Java Level and Compatibility Testing

### 7.1. Choosing Compilation Commands

| Goal | Sample Command | Key Reminders |
|---|---|---|
| Compile standard syntax for Java 25 | `javac --release 25 BaseImportDemo.java` | Requires a `javac` supporting target 25; no preview flag needed just to use module imports. |
| Compile `import module` source specifically on **JDK 24** | `javac --enable-preview --release 24 BaseImportDemo.java` | Java 24 is Second Preview; run the preview program with the same JDK 24 and `--enable-preview`. |
| Control `java.se` module dependency in the unnamed module | `javac --release 25 --add-modules java.se SeImportDemo.java` | `java.se` is not a default root module of the unnamed module. |
| Catch syntax/option issues and warnings when upgrading JDK | `javac --release 25 -Xlint:all BaseImportDemo.java` | Linting is an additional check; successful compilation alone does not prove runtime compatibility. |
| List exported APIs of a module | `java --describe-module java.sql` | Verify `exports`, `requires transitive`, and `opens` on the running JDK. |

Note when a project must support Java 21 or older JDKs: `import module` does not exist in those baselines. For shared libraries needing pre-25 JDK support, **single-type imports** and **package imports** remain stable, clear, and independent of module imports. Being able to compile source on JDK 25 does not mean target-25 `.class` files can run on a Java 21 or Java 24 runtime.

### 7.2. Valuable Checks Before Upgrading

1. **Compile on the target release:** explicitly set `--release`, check `javac`/JDK versions, and check for "module is not read", "module not found", colliding type names, and APIs missing in the target runtime.
2. **Inspect the module graph:** verify `module-info.java`, `to ...` qualified exports, `requires transitive` dependencies, and how modules are resolved from the module path.
3. **Measure real-world compatibility:** run unit/integration tests on the intended JDK version and distribution; also verify reflection, service loading, native libraries, and custom runtime images packaged with `jlink`.
4. **Check related libraries:** if using Stream Gatherers, Class-File API, virtual threads, AOT, or ML-KEM/ML-DSA, evaluate compatibility of those APIs/JVM features separately. `import module` **only** changes how type names are written and cannot itself improve throughput, startup time, or security.
5. **Keep source code unambiguous:** for modules with many colliding names, add single-type imports or fully qualified names rather than trying to force a single `import module` line.

### 7.3. Diagnosing Common Errors

| Symptom | Most Likely Cause | Fix |
|---|---|---|
| `'module' not expected` or syntax error near `import module` | Language baseline is too old, or Java 24 preview is not enabled. | Use a Java 25+ compiler with matching `--release`; if forced to use JDK 24, enable preview on JDK 24 itself. |
| `module ... is not read` | Named module does not `requires` the imported module, or the module is not resolved in the graph. | Check `module-info.java`, `requires`, `--module-path`, and `--add-modules` depending on project type. |
| `module not found: ...` | Wrong module name, missing JAR/module, or runtime image stripped the module. | Use `java --list-modules`, `java --describe-module`, and inspect the module path. |
| `cannot find symbol` for a type inside an imported module | Type is not `public`, package is not exported to the current module, or type belongs to a package not included in transitive exports. | Use public APIs or import the exact module; do not rely on internal packages. |
| `reference to List is ambiguous` | Same type name exported by multiple packages/modules. | Add `import java.util.List;` or use a fully qualified name. |
| Code works on classpath but fails when converted to a named module | Named modules must declare readable dependencies and obey exports; resolution differs from the unnamed module. | Add appropriate `requires`, run with module path, and test the module graph. |
| `import module java.se;` reports module not readable in a classpath program | `java.se` is not included by default in the root modules of the unnamed module. | Add `--add-modules java.se` to the appropriate compile/run configuration. |
| Java 24 preview flags remain after upgrading to Java 25+ | Build configuration retained the old development path. | Remove preview flags if only using standardized features, recompile for the right target, and evaluate remaining previews separately. |

## 8. Reinforcement Exercises

**Exercise 1 — Analyze export scope:** Using the `shop.api` example in section 3, explain why `shop.partner` and `shop.model` are imported into `shop.client`, whereas `shop.runtime` and `shop.impl` are not. Then change `requires transitive shop.model;` to `requires shop.model;` and predict the impact on type names used in `shop.client`.

**Exercise 2 — Verify Java SE:** Compile `BaseImportDemo.java` with Java 25+ and observe the Gatherers output. Replace `import module java.base;` with individual package imports for `List`, `Stream`, and `Gatherers`; verify that the result remains identical.

**Exercise 3 — Resolve colliding names:** Try `AmbiguousList.java` before and after adding `import java.util.List;`. Then add `import module java.desktop;` as well and find a practical example with the name `Label`; use fully qualified names so there is no ambiguity.

**Exercise 4 — Named module vs. unnamed module:** Run `SqlImportsDemo.java` as a regular program, then practice the `com.example.report` structure in section 6. Point out which file contains `requires`, which file contains `import module`, and explain why the two declarations do not replace each other.

## 9. Practical Takeaways

`import module M;` is Java syntax **standardized since JDK 25** that reduces type imports when a module exposes its API across multiple packages. The exact scope depends on **exported packages**, module readability, **qualified exports**, and **`requires transitive`** dependencies. This declaration imports `public` top-level types on demand, does not grant access to internal packages, and does not replace JPMS `requires`.

For systems upgrading from Java 24, remove preview dependencies when moving to JDK 25+ and maintain compile/runtime tests against the proper baseline. For long-lived codebases, use module imports where they cut down import lines while keeping type origins clear; when name conflicts arise or older JDK support is required, explicit imports remain the better choice.

## 10. Official Sources and Further Reading

1. [OpenJDK — JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — historical status in Java 24.
2. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — standard feature starting in Java 25.
3. [Oracle Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — `java.base`, `java.sql`, `java.se`, and colliding name examples.
4. [Java Language Specification, Java SE 25 — §7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5) — syntax and exact conditions for import scope.
5. [Java Language Specification, Java SE 25 — §6.4.1 Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1) — precedence order between package imports and module imports.
6. [Oracle Java SE 27 — Java Language Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html) — newer release specification reference (2026).
7. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms transition from preview in Java 23–24 to standard in Java 25.
8. [Oracle JDK 25 — `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `--add-modules`, `--module-path`.
9. [Oracle Java SE 24 — Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — reference for working on JDK 24 specifically when migrating legacy code.

> **Version note:** The commands above are examples for their respective JDKs, not advice to keep Java 24 preview in current production environments. When using another JDK or vendor, verify `java --version`, `javac --version`, and the actual module list before deploying.
