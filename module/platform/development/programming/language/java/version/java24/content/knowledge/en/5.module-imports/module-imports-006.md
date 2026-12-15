# `requires transitive java.base` and the Impact of `import module java.se`

> **Chapter:** Module Imports. This lesson belongs to `JAVA_VERSION_JAVA24`, focusing on the **`requires transitive java.base;`** change and how this change expands the set of usable types with **`import module java.se;`**. This is knowledge about import syntax and module readability in the Java Platform Module System (JPMS), helping you choose how to import APIs appropriately before developing Java applications using newer libraries such as Stream Gatherers, the Class-File API, virtual threads, AOT, or cryptographic APIs. Those APIs may reside in different modules and require examining their dependency scopes individually.

**Version milestone:** In **Java 24**, module import declarations belong to **JEP 494 — Second Preview**, requiring preview to be enabled when compiling/running source code using this syntax. Starting in **Java 25**, the feature became **officially standardized** via **JEP 511**; the same syntax can be used without enabling preview. This lesson uses only mechanisms still relevant today and clearly notes version differences, in the spirit of choosing knowledge applicable in practice.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **`requires`** and **`requires transitive`** in `module-info.java` from **`import module`** in a `.java` file.
2. Explain why every module can read `java.base`, yet a normal Java file **does not automatically import** all types from `java.base`.
3. Describe the significance of the Java 24 change: permitting `requires transitive java.base`, while `java.se` requires `java.base` in this way.
4. Explain the exact set of types that `import module java.se;` can bring into short-name scope, and its limits.
5. Run examples on Java 24 and Java 25+ with the proper flags, including `--add-modules java.se` when needed.
6. Resolve class name collisions caused by broad imports; know when to use type, package, or module imports.

## 2. Three Commonly Confused Concepts

| Syntax | Where does it appear? | Primary effect |
|---|---|---|
| `requires java.sql;` | `module-info.java` of a **named module** | The current module depends on and can read `java.sql`. |
| `requires transitive java.sql;` | `module-info.java` | The current module reads `java.sql`, and modules reading the current module will also read `java.sql` transitively. |
| `import module java.sql;` | Java source file, in the `import` section | Allows using **short names** for top-level `public` types in packages exported by `java.sql` and related modules permitted by transitivity. |

Core differences:

- **Module readability**: the current module has permission to *read* another module in the module graph.
- **Import declaration**: the compiler allows **looking up types by simple name** within a compilation unit, e.g., writing `List` instead of `java.util.List`.
- **Package export and accessibility**: even if a module is read, code can only access types that the module exports to the consuming module and that satisfy Java's access rules.

**`import module M;` is not equivalent to `requires M;`.** An import does not replace declaring a dependency in `module-info.java`, nor does it make module `M` readable if it has not been resolved in the module graph.

## 3. Why Is `java.base` a Special Case?

`java.base` is the foundational module of Java SE, containing very frequently used APIs: `java.lang`, `java.util`, `java.io`, `java.nio.file`, `java.time`, `java.util.stream`, and many other packages. Most ordinary Java code depends on these types.

JPMS rules since Java 9:

- Every **named module** (except `java.base` itself) implicitly depends on/reads `java.base` if that dependency is not explicitly written.
- Every ordinary Java source file implicitly has an import equivalent to `import java.lang.*;`. This explains why you can write `String`, `System`, or `Integer` without an import.
- However, readability of `java.base` **does not automatically bring** all types from `java.util`, `java.time`, or `java.nio.file` into short-name scope.

Example before using module imports:

~~~java
import java.util.List;
import java.time.LocalDate;
import java.nio.file.Path;

public class BasicImports {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình");
        LocalDate day = LocalDate.of(2026, 1, 15);
        Path file = Path.of("notes.txt");
        System.out.println(names + " | " + day + " | " + file);
    }
}
~~~

All three—`List`, `LocalDate`, and `Path`—come from `java.base`. `String` and `System` work directly because `java.lang` is implicitly imported. This rule still holds in modern Java.

**The problem:** In the JPMS ecosystem, a module's API often uses in its methods/fields types belonging to multiple transitively required modules. Importing each package with `import some.package.*;` is both verbose and cannot automatically expand along a module's `requires transitive` edges.

## 4. How Does `import module M;` Work?

Syntax:

~~~java
import module M;
~~~

A module import brings into scope **on demand** top-level `public` types from:

1. Packages exported by `M` that are currently accessible.
2. Packages exported by **modules that the current module reads by virtue of reading `M`**; this group arises from `requires transitive` dependency chains.

Example:

~~~java
import module java.base;

public class BaseImport {
    public static void main(String[] args) {
        Map<String, Integer> scores = Map.of("Java", 24);
        LocalDate date = LocalDate.of(2026, 1, 15);
        Path path = Path.of("result.txt");
        System.out.println(scores + " | " + date + " | " + path);
    }
}
~~~

`Map`, `LocalDate`, and `Path` belong to three different packages, yet all are within packages exported by `java.base`.

- **JDK 24:** compilation requires `--enable-preview --release 24`.
- **JDK 25+:** the `import module java.base;` syntax is standard, needing no `--enable-preview`.

What has not changed: a module import affects **only the single source file** containing that `import`; it does not import on behalf of all files in the package or project.

## 5. Change in Java 24: `requires transitive java.base`

Before Java 24, Java already had `requires transitive` for modules to publish public dependencies. However, `java.base` was an exception: you could not write `requires transitive java.base;` in a module declaration, because every module depends on `java.base` by default.

In **Java 24 / JEP 494**, the rule was amended to **permit transitive dependencies on `java.base`**. Because the set of types imported by `import module M;` is computed from what `M` exports and `M`'s transitive dependencies, this change solves the need to **include `java.base` APIs in the import chain**.

Example model of an API-aggregating module's `module-info.java`:

~~~java
module demo.api.bundle {
    requires transitive java.base;
}
~~~

In Java 24, the `requires transitive java.base;` line uses the mechanism added with JEP 494; in Java 25+ this mechanism is standardized. This is an **example of a module descriptor**, not a `requires` line to place inside an ordinary Java class file.

A module `demo.consumer` that has `requires demo.api.bundle;` and a source file with `import module demo.api.bundle;` can receive types exported by `java.base` through this transitive dependency, following module import rules.

### Understanding the Purpose of the Change

- Every module could already read `java.base`, so adding `requires transitive java.base;` is not merely "unlocking permission to use `String`".
- The meaningful point is that the **transitive** relationship lets `import module M;` derive the set of imported types from `java.base` via `M`.
- Do not automatically add `requires transitive java.base;` to every module in a project: when you do not intend to expose it through module imports, this line adds little practical value.

This change **does not** permit reading any internal JDK packages. **Unexported** or conditionally exported packages remain governed by module access rules and API boundaries.

## 6. Why Is `import module java.se;` Special?

`java.se` is an **aggregator module**: it **exports no packages itself**, yet transitively requires other standard Java SE modules. Thus it can represent a broad set of standard APIs.

In Java 24, the `java.se` module declaration gained a **`requires transitive java.base`** relationship. You can visualize part of the dependency graph (simplified, not the complete `module-info.java`):

~~~mermaid
flowchart LR
    A["import module java.se;"] --> B["java.se<br/>Aggregator module"]
    B -->|"requires transitive"| C["java.base<br/>java.util / java.time / java.nio"]
    B -->|"requires transitive"| D["java.sql<br/>java.sql"]
    B -->|"requires transitive"| E["java.xml<br/>javax.xml / org.w3c.dom"]
    B -->|"requires transitive"| F["java.desktop<br/>java.awt / javax.swing"]
    B -->|"and other Java SE modules"| G["Exported Java SE APIs"]
~~~

Thanks to `requires transitive java.base`, **`import module java.se;` also imports types from packages exported by `java.base`**, alongside types from the other transitively required Java SE modules.

| API/Type | Providing Module | Can it be imported via `import module java.se;`? |
|---|---|---|
| `Map`, `List`, `Stream`, `Path`, `LocalDate` | `java.base` | Yes, thanks to the new transitive relationship from Java 24. |
| `Connection` | `java.sql` | Yes, if `java.se` is resolved and readable by the current module. |
| `DocumentBuilderFactory` | `java.xml` | Yes. |
| `JFrame`, `java.awt.List` | `java.desktop` | Yes, though name collisions with other types may occur. |
| `HttpServer` | `jdk.httpserver` | **No** via `java.se` alone: `jdk.httpserver` is a JDK-specific module, not part of this Java SE module set. |
| Types in a non-`exports` package | Any module | **No**: module imports do not bypass encapsulation. |

### Before and After the Change

**Before Java 24:** `java.se` did not publish `java.base` with `requires transitive`, so you could not expect a standalone module import of `java.se` to import all of `java.base`.

**Since Java 24:** `java.se` transitively publishes `java.base`. A single `import module java.se;` can represent **all exported Java SE APIs** in the applicable scope, including `java.base`. This is the concrete rationale behind the JEP 494 adjustment, and it was retained when the feature was standardized in Java 25.

## 7. Hands-On: Using `java.base`, `java.sql`, and `java.xml` with One Module Import

Create **`SeApiDemo.java`**:

~~~java
import module java.se;
import java.util.List; // Explicitly pick List to avoid collision with java.awt.List

public class SeApiDemo {
    public static void main(String[] args) {
        List<String> lessons = List.of("Java", "Module");
        Path report = Path.of("report.txt");
        LocalDate date = LocalDate.of(2026, 1, 15);

        System.out.println("Bài học: " + lessons);
        System.out.println("Tệp: " + report);
        System.out.println("Ngày: " + date);
        System.out.println("SQL module: " + Connection.class.getModule().getName());
        System.out.println("XML module: "
                + DocumentBuilderFactory.class.getModule().getName());
    }
}
~~~

Types used in the source code:

- `List`, `Path`, and `LocalDate` are all from **`java.base`**.
- `Connection` is from **`java.sql`**, referenced only as a type—**no actual DB connection is opened**.
- `DocumentBuilderFactory` is from **`java.xml`**, referenced only as an API class—**no actual XML file is processed**.
- `import java.util.List;` is intentionally added to resolve the `List` collision with `java.awt.List` that can be imported via `java.desktop`.

Expected output:

~~~text
Bài học: [Java, Module]
Tệp: report.txt
Ngày: 2026-01-15
SQL module: java.sql
XML module: java.xml
~~~

### Running Specifically on JDK 24

Confirm versions:

~~~shell
java --version
javac --version
~~~

Run the source code directly (from the directory containing the file):

~~~shell
java --enable-preview --source 24 --add-modules java.se SeApiDemo.java
~~~

Or compile and then run:

~~~shell
mkdir out
javac --enable-preview --release 24 --add-modules java.se -d out SeApiDemo.java
java --enable-preview --add-modules java.se -cp out SeApiDemo
~~~

Options:

- `--enable-preview`: mandatory for module import syntax **in Java 24**.
- `--release 24` (`javac`) or `--source 24` (source-file mode): specifies the Java 24 language level for preview.
- `--add-modules java.se`: includes `java.se` in the **resolved module graph** of the program running in the **unnamed module**. Per Oracle documentation, `java.se` is not in the default root modules set of the unnamed module, so it must be specified explicitly.
- `-d out` and `-cp out`: separates bytecode from source code and tells the JVM where to find compiled classes.

**Note:** When using source-file mode, launcher flags go **before the `.java` file name**. Tokens after the file name are treated as program arguments.

### Running on Java 25 and Later

The same `SeApiDemo.java` file can use the standardized syntax:

~~~shell
java --add-modules java.se SeApiDemo.java
~~~

Or:

~~~shell
javac --add-modules java.se -d out SeApiDemo.java
java --add-modules java.se -cp out SeApiDemo
~~~

On Java 25+, **do not add `--enable-preview` just for `import module` syntax**: the feature is already official. Keep `--add-modules java.se` when running unnamed module code so it does not depend on a machine's root modules configuration.

## 8. Broad Module Imports Easily Cause Name Conflicts

`import module java.se;` pulls type names from very many packages. As a result, types with **colliding simple names** can become ambiguous.

Example:

~~~java
import module java.se;

public class AmbiguousList {
    List<String> names = List.of("Java");
}
~~~

When both `java.util.List` and `java.awt.List` are imported on demand simultaneously, `List` is no longer a unique simple name. The compiler will report an **ambiguous reference**.

### Resolution 1: Select the Type with an Explicit Import

~~~java
import module java.se;
import java.util.List;

public class ResolvedList {
    List<String> names = List.of("Java");
}
~~~

The single-type import (`import java.util.List;`) takes precedence and clarifies intent.

### Resolution 2: Use Fully Qualified Names

~~~java
import module java.se;

public class ExplicitList {
    java.util.List<String> names = java.util.List.of("Java");
}
~~~

You can also use a package-scoped import:

~~~java
import module java.se;
import java.util.*;

public class PackageList {
    List<String> names = List.of("Java");
}
~~~

Since Java 24, **type-import-on-demand** such as `import java.util.*;` has shadowing rules giving it precedence over colliding type names from module imports. This was also a specific change of the second preview, retained upon standardization.

**Design rule:** In large applications, use broad imports only when the benefit is clear. For files frequently handling `java.awt.List`, `java.util.List`, `java.awt.Label`, or `java.lang.classfile.Label` (Class-File API), specify the type name with a single-type import or qualified name to avoid errors and help reviewers understand intent.

## 9. Module Imports Do Not Replace Dependency Requirements

Distinguish two development scenarios:

| Scenario | What to do? |
|---|---|
| Simple program `.java` file, **unnamed module**, needing `java.se` | Use `import module java.se;` and `--add-modules java.se` at build/run time. |
| Class in a **named module** needing library APIs from `java.se` | Declare appropriate readability in `module-info.java`, e.g. `requires java.se;`, then use `import module java.se;` in files that want to import the types. |
| Only need `java.util`, `java.time`, and `java.nio` | Prefer `import module java.base;` or import a few specific types; no need to pull all of `java.se` into the resolution graph. |
| Want other modules to see a dependency API through your own module | Consider `requires transitive ...` in `module-info.java` to reflect the public API surface. |
| Need an internal unexported API | `import module` is insufficient; use publicly supported APIs instead of depending on internal packages. |

**Minimal conceptual example** for a modular project (two files in two different locations):

`src/demo.app/module-info.java`:

~~~java
module demo.app {
    requires java.se;
}
~~~

`src/demo.app/demo/app/Main.java`:

~~~java
package demo.app;

import module java.se;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3);
        System.out.println("Tổng: "
                + values.stream().mapToInt(Integer::intValue).sum());
    }
}
~~~

A named module layout requires a **module source path / module path** and corresponding compile commands. This snippet illustrates the difference between `requires` and `import`; if you have not studied JPMS yet, complete the `SeApiDemo.java` example in section 7 first.

## 10. Inspecting the Module Graph and Diagnosing Errors

You can inspect available modules and metadata from the active JDK:

~~~shell
java --list-modules
java --describe-module java.se
java --describe-module java.base
~~~

On JDK 24 or newer JDKs with this change, the description of `java.se` shows the transitive dependency on `java.base`; other Java SE modules will also appear. Exact output lines depend on the JDK version.

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `import module java.se` reports preview disabled on JDK 24 | JEP 494 is not enabled | Add `--enable-preview` and `--release 24` or `--source 24` in the proper context. |
| `module not found: java.se` / imported module not readable | `java.se` is unresolved or the JDK in use lacks the expected module | Check `java --list-modules`, add `--add-modules java.se` for the unnamed module, and check the module path for named modules. |
| `reference to List is ambiguous` | `java.util.List` and `java.awt.List` share the same simple name | Add `import java.util.List;` or write `java.util.List`. |
| `cannot find symbol Path` after removing module import | `Path` belongs to `java.nio.file`, which is not implicitly imported in ordinary classes | Add `import java.nio.file.Path;` or `import module java.base;`. |
| Using `requires transitive java.base;` causes an older Java compiler to fail | Mechanism was relaxed in JDK 24 (preview) and standardized in JDK 25 | Pick a suitable JDK or omit this line when targeting older JDKs. |
| Using `import module java.se;` cannot find `jdk.httpserver.HttpServer` | Module `jdk.httpserver` is not part of the Java SE aggregator module | Declare/add `jdk.httpserver` to the module graph when needed, and import the module or type separately. |
| Build succeeds on JDK 24 but running preview `.class` files on another runtime fails | Preview bytecode depends on the JDK version and runtime flags | Recompile with the target JDK and run compatibility tests; do not treat preview artifacts as cross-version guarantees. |

**Finding the root cause:** Do not assume every `cannot find symbol` is a missing `import`. Check in order: **type name**, **whether the module exists**, **whether the module is resolved and readable**, **whether the package is exported**, **whether imports conflict**, and **whether preview is enabled on JDK 24**.

## 11. Limits, Trade-Offs, and Adoption Guidelines

`import module java.se;` is beneficial when:

- Writing examples or exploring Java SE APIs across multiple modules in a single file.
- Writing short programs that need various standard modules such as `java.sql`, `java.xml`, and `java.base`.
- Wanting to leverage JPMS's representation of an API group via a `requires transitive` chain.

Consider carefully when:

- Code contains many types with colliding simple names. They force extra imports, potentially negating the benefit of broad imports.
- A project aims to keep its module graph minimal or run in a custom runtime image. `--add-modules java.se` pulls the aggregator module's dependencies into the resolution graph; choose based on actual application needs and re-verify when building runtime images.
- Application APIs are published for other modules. `import module` makes source code more concise but **does not publish** dependencies in `module-info.java`; `requires`/`requires transitive` design still needs separate consideration.
- A project must be compatible with both Java 24 and Java 25+. On JDK 24 preview must be enabled; Java 25+ has the standard feature. Compile on the target JDK, retest when upgrading, and prefer a currently supported JDK for operational environments.

In particular, **`java.se` does not mean all `jdk.*` modules or third-party libraries**. It represents the Java SE scope present in the runtime and remains subject to exports/readability rules, not a shortcut around module system boundaries.

## 12. Self-Check Exercises

1. **Inspect modules:** Run `java --describe-module java.se` on your available JDK. Locate `requires transitive java.base` and explain its role for `import module java.se;`.
2. **Practice broad import:** Create `SeApiDemo.java` from section 7 and run it with the right options for your JDK version. State which module provides each of `List`, `Path`, `LocalDate`, `Connection`, and `DocumentBuilderFactory`.
3. **Trigger a conflict:** Remove `import java.util.List;` and recompile. Explain any error; fix it using a single-type import or a fully qualified name.
4. **Limits of `java.se`:** Try using the `HttpServer` type with only `import module java.se;`. Then identify the exact module containing it and explain why `java.se` cannot import this type.
5. **Compare import levels:** Replace `import module java.se;` with `import module java.base;`. Identify exactly which types in `SeApiDemo` remain usable and which require another module/import.
6. **Reason about transitivity:** Suppose a module declares `requires transitive java.base;`. Explain why this **does not merely grant permission to use `String`** to other modules, but affects importing APIs via `import module`.

You have understood the lesson when you can trace **`java.se` → `requires transitive java.base` → types imported on demand**, while pointing out the differences between **readability**, **exports**, and **import declarations**.

## Official Reference Documentation

1. Oracle, [Module Import Declarations — Java 24](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — `import module java.se` examples, `--add-modules java.se` requirement, and explanation of `requires transitive java.base`.
2. Oracle, [Module Import Declarations (Second Preview) — JLS 24](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html) — import scope rules, transitive relationships, and the `java.base` change.
3. Oracle, [Module Import Declarations — Java 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — guidance with the standardized feature.
4. Oracle, [Java Language Changes by Release — Java 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms JEP 511 becoming a standard feature of Java 25.
5. OpenJDK, [JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) and [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — context, scope, and standardization process.
