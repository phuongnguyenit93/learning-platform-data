# JEP 494: Module Import Declarations — Second Preview in Java 24

## 1. Goals and Context

**Module Import Declarations** allow you to bring public types from the packages exported by a module into scope with a single statement:

```java
import module java.base;
```

In **Java SE 24**, this is the **second preview** under [JEP 494](https://openjdk.org/jeps/494), following JEP 476 in Java 23. Starting in **Java SE 25**, the feature became **permanent (final)** under [JEP 511](https://openjdk.org/jeps/511). Therefore, understanding the syntax, import scope, and name collision resolution remains useful when developing on newer JDKs; the `--enable-preview` requirement in this lesson applies only when **compiling/running with JDK 24**.

This lesson belongs to the **Module Imports** topic in the Java 24 curriculum. After completing it, you will be able to:

1. Explain why `import module M;` shortens the `import` list while still respecting the Java Platform Module System (JPMS).
2. Distinguish `import module` from `import package.*`, `requires`, and `requires transitive`.
3. Correctly read import rules based on `exports`, module readability, and transitive dependency relationships.
4. Analyze the key changes in the **second preview** compared to the first preview in Java 23.
5. Run examples on JDK 24, resolve name collisions or unresolved module errors, and make sound choices for maintained codebases.

> **Status note:** Do not refer to `import module` generally as a "current" preview feature: that is the historical status **of Java 24**. From Java 25 onward, this syntax has been standardized. For real-world deployments, verify the target JDK version, vendor support, and the corresponding release documentation.

## 2. The Problem: Multiple Packages Belonging to the Same Module

Before `import module`, a program using multiple types across different packages in `java.base` typically needed:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
```

Wildcard imports still required repeating every package name:

```java
import java.time.*;
import java.util.*;
import java.util.function.*;
import java.util.stream.*;
```

The reason is that **package** and **module** are two different levels of organization: `import java.util.*;` only imports types from `java.util`, **not** including `java.util.stream`, `java.util.function`, or any subpackages. Java 9 introduced modules to group packages into a single API-providing unit, but lacked a syntax to import types by module.

With Java 24 when preview is enabled, or Java 25+ where the feature is standard, you can write:

```java
import module java.base;
```

This imports **types from the exported packages** of `java.base` on demand during name resolution. It does not import everything in the JDK, does not directly import static fields/methods, and does not bypass the `exports` or `requires` rules of the module system.

## 3. Exact Syntax and Scope

According to [JLS 24, preview specification §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html), the syntax is:

```text
SingleModuleImportDeclaration:
    import module ModuleName ;
```

Examples:

```java
import module java.base;
import module java.sql;
```

The import scope is determined as follows:

| Component | What does `import module M;` do? |
| --- | --- |
| `public` types in packages **exported** by `M` to the current module | Imported *on demand*; short names can be used if there is no conflict |
| `public` types in modules read by the current module via `M`'s **`requires transitive`** relationships | Can also be imported on demand; the rule applies recursively along the module readability graph |
| Packages not in `exports` or only in `exports ... to` for another module | **Not** imported by this statement |
| Non-`public` types, inaccessible `private`/`protected` members | Access permissions are **not** opened |
| `static` members of a class | Not imported like `import static`; still accessed via class name or a separate `import static` |
| Other source files in the same package | Do not automatically inherit imports from this file: each compilation unit has its own import scope |

Specifically, `java.sql` has **transitive** dependencies on modules providing APIs such as `java.logging` and `java.xml`. Therefore, when modules are properly resolved/read, `import module java.sql;` allows using types from `java.sql` along with exported types from those transitive modules. This does **not** mean every indirect module in the dependency graph is imported: distinguish `requires transitive` from an ordinary `requires` dependency.

### 3.1. How is `import module` different from `requires`?

In a JPMS project, the two statements serve different roles:

```java
// module-info.java — describes dependencies between modules
module com.example.app {
    requires java.sql;
}
```

```java
// App.java — allows using short class names in this compilation unit
import module java.sql;

class App {
    java.sql.Connection connection;
}
```

- **`requires java.sql;`** in `module-info.java` determines whether the application module can **read** `java.sql`.
- **`import module java.sql;`** in a source file determines which exported type names can be used **without a fully qualified package name**.
- **`requires transitive java.sql;`** also exposes the transitive dependency to modules that **depend on this application**; this is a module API design decision, completely different from abbreviating type names in a source file.

The specification requires that the module named in `import module M;` must **be readable by the current module**, otherwise a compile-time error occurs. The import statement **does not automatically add** `requires`, does not resolve missing modules, and does not replace `--module-path`/`--add-modules` when the tools require those options.

Code without `module-info.java` can still use `import module` in the **unnamed module**, provided the target module is in the set of resolved modules and is readable. This is the common case when using `java.base` and `java.sql` in classpath applications.

### 3.2. Effect is Limited to Shortening Type Names

Both expressions below reference the same type:

```java
import module java.base;

class TypeNames {
    List<String> a = List.of("a");
    java.util.List<String> b = java.util.List.of("b");
}
```

Java does not generate a new version of `List` just because `import module` is used. Likewise, an import declaration does not make the `java.lang.classfile` API available on JDKs prior to Java 24, nor does it automatically enable AOT, Stream Gatherers, or virtual thread improvements. Those capabilities depend on the **actual JDK version and runtime behavior**.

## 4. Key Changes in the Second Preview (JEP 494)

| Aspect | Java 23 — JEP 476 (first preview) | Java 24 — JEP 494 (second preview) |
| --- | --- | --- |
| Importing exported packages of a module via `import module M;` | Introduced | Continues to be supported |
| `import java.awt.*;` alongside `import module java.base;` and `import module java.desktop;` | Module import shadowing rules were not yet adjusted as in the second preview | **Type-import-on-demand** can shadow types imported via module import, making name conflict resolution more convenient |
| Transitive dependency on `java.base` in `module-info.java` | Direct `requires transitive java.base` declaration was not yet permitted | Permitted, as it is useful for API-aggregating modules |
| `java.se` | Did not have the transitive relationship to `java.base` as in the second preview | `java.se` declares a transitive dependency on `java.base`, allowing the full Java SE API to be imported via `import module java.se;` once the module is resolved |

These changes are documented in the [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) and the [JEP 494 preview JLS specification](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html). Java 25 finalized the feature under JEP 511 **without significant syntax design changes**, so understanding these rules accurately remains valuable on newer JDKs.

### 4.1. Why does `java.se` require attention?

`java.se` is an aggregator module for Java SE APIs and does not directly export any packages itself. It has `requires transitive` dependencies on many other modules; starting in Java 24, a transitive relationship to `java.base` was also added as part of the preview. As a result:

```java
import module java.se;
```

can import on demand types from the **entire exported and readable Java SE API**. However, `java.se` is **not part of the default root module set** for applications running in the unnamed module. If you use types from those modules, Java 24 may require, for example:

```bash
javac --enable-preview --release 24 --add-modules java.se SeDemo.java
java --enable-preview --add-modules java.se SeDemo
```

For single-file source-code execution on JDK 24:

```bash
java --enable-preview --add-modules java.se SeDemo.java
```

In these commands, `--add-modules java.se` ensures the aggregator module is **resolved**; `--enable-preview` enables Java 24's **module import syntax**. The two options solve **two different problems**. On JDK 25+, the module import syntax itself no longer requires `--enable-preview`, but the requirement for the module to be resolved/read still applies.

## 5. Hands-On Practice with JDK 24

### 5.1. Verify Tool Versions

Before trying the **second preview** examples, check:

```bash
java --version
javac --version
```

Both tools must belong to **JDK 24**. `--enable-preview` only enables preview features **of the current JDK release**, so you cannot use a JDK 25+ `javac` to recompile **Java 24 preview** features with `--release 24 --enable-preview`.

### 5.2. Basic Example: One Import for Multiple Packages in `java.base`

Create `ModuleImportDemo.java`:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 29);
        List<Integer> values = List.of(2, 4, 6);
        int total = values.stream().mapToInt(Integer::intValue).sum();
        System.out.println(day + " - sum=" + total);
    }
}
```

`LocalDate` belongs to `java.time`; `List` belongs to `java.util`; `Integer` belongs to `java.lang`. These are public types in packages exported by `java.base`, so they can be referenced by short names with a module import.

Compile and run **on JDK 24**:

```bash
javac --enable-preview --release 24 ModuleImportDemo.java
java --enable-preview ModuleImportDemo
```

Expected output:

```text
2026-11-29 - sum=12
```

The `javac` command may display notes/warnings about using preview features; that is normal on JDK 24. To view detailed diagnostics, add `-Xlint:preview` to the compile command.

If you just want to test a single file, JDK 24's source-file mode also supports it:

```bash
java --enable-preview --source 24 ModuleImportDemo.java
```

Flags must be placed **before the file name**. In source-file mode, the launcher compiles and runs the source code in a single command, though when building JARs or class files for real applications, you should still test the `javac` and `java` steps separately.

### 5.3. Transitive Example: The `java.sql` Module

`java.sql` exports types like `Connection` and has transitive dependencies on `java.logging`/`java.xml`. Try `SqlModuleImportDemo.java`:

```java
import module java.sql;

public class SqlModuleImportDemo {
    public static void main(String[] args) {
        Connection connection = null;
        Logger logger = Logger.getLogger("module-import-demo");
        logger.info("Connection configured: " + (connection != null));
    }
}
```

`Connection` is declared in `java.sql`, while `Logger` is in `java.util.logging` from the `java.logging` module. The module import declaration brings in exported types from modules made readable through transitive relationships. This example does not require a real database connection.

```bash
javac --enable-preview --release 24 SqlModuleImportDemo.java
java --enable-preview SqlModuleImportDemo
```

The log line outputs `Connection configured: false`; the **timestamp and formatting** of the message may vary by runtime. If a module is not in the default resolved set for a specific Java configuration, you need to add the appropriate module options.

### 5.4. Aggregator Module Example: `java.se`

Create `SeDemo.java`:

```java
import module java.se;

public class SeDemo {
    public static void main(String[] args) {
        List<String> names = List.of("A", "B");
        Color color = Color.BLUE;
        System.out.println(names.size() + " / " + color.getBlue());
    }
}
```

`List` is from `java.base`, `Color` is from `java.desktop`. With the **unnamed module**, enable preview and request resolution of `java.se`:

```bash
javac --enable-preview --release 24 --add-modules java.se SeDemo.java
java --enable-preview --add-modules java.se SeDemo
```

Expected output:

```text
2 / 255
```

This example does **not** prove that desktop applications should always import all of `java.se`. In real-world projects, specific imports are usually easier to review and help avoid name collisions. Use the aggregator module only when your goal genuinely calls for that convenience.

## 6. Type Name Collisions and How to Resolve Them

Importing multiple modules simultaneously can bring types from different packages with the **same simple name** into scope. For example:

```java
import module java.base;
import module java.desktop;

class AmbiguousExample {
    List<String> names; // Ambiguous: java.util.List or java.awt.List
}
```

In Java 24, `java.base` exports `java.util.List`, and `java.desktop` exports `java.awt.List`. When using `List` without package qualification, the compiler reports an ambiguous reference. Similarly, `Label` can collide between `java.awt.Label` and `java.lang.classfile.Label` (the Class-File API standardized in Java 24).

Three ways to handle this:

**1. Add a single-type import — clearest when only a few types are needed:**

```java
import module java.base;
import module java.desktop;
import java.util.List;

class ResolvedList {
    List<String> names = List.of("Java", "24");
}
```

**2. Use type-import-on-demand to prioritize a package — a rule clarified in the second preview:**

```java
import module java.base;
import module java.desktop;
import java.awt.*;

class AwtListExample {
    List awtList = new List(); // java.awt.List
}
```

**3. Use fully qualified names where ambiguity might arise:**

```java
import module java.base;
import module java.desktop;

class QualifiedTypes {
    java.util.List<String> names = java.util.List.of("a");
    java.awt.List widget = new java.awt.List();
}
```

The first option is usually easiest to maintain when distinguishing between two `List` or two `Label` types. Avoid bringing multiple large modules into the same file if you only need a few types, because the number of potential name collisions grows as new public APIs are added in future JDKs.

**Rule to remember:** `import module` only imports types on demand; when multiple types share the same name across module imports, you must disambiguate using a regular import or a fully qualified name. On Java 24, `import java.awt.*` also has a rule to *shadow* types imported via `import module`, so resolution outcomes differ from some Java 23 experimental examples. See [JLS preview §6.4.1 and §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html).

## 7. Common Misconceptions in Practice

| Misconception | Accurate Understanding |
| --- | --- |
| `import module java.base;` is how an application declares a dependency on `java.base` | `import` affects name resolution in a source file; module dependencies belong to `requires`/module resolution. Every Java module already reads `java.base` by foundational rule |
| `import module M;` means importing all packages/types including `internal` ones | Only pulls **public** types from **exported and accessible** packages; does not break JPMS encapsulation |
| `requires transitive M` and `import module M` are equivalent | `requires transitive` alters the readability graph; `import module` only lets you refer to types by short names within a compilation unit |
| Using `--enable-preview` is enough to use any module | Modules still need to be resolved/read; `java.se` in the unnamed module is a common example requiring `--add-modules java.se` |
| Using `import module` automatically provides Stream Gatherers, Class-File API, AOT, or ML-KEM/ML-DSA | Import only affects type names in source code. Availability of APIs, algorithms, and runtime behavior depends on the JDK/version/provider |
| Java 24 preview means the syntax is still preview on all newer JDKs | **Java 25 standardized this feature**. Always verify status from the target release documentation |
| Code using Java 24 preview can run its class files unchanged on JDK 25+ | Java 24 preview class files have version constraints; recompile on the target JDK and run compatibility tests |

### How to Decide Whether to Use `import module`

`import module` is useful for learning examples, JShell, experimental programs, applications using many types across packages of a single module simultaneously, and certain modular libraries with well-grouped APIs. For production codebases, weigh **dependency clarity** and **type name collision risks** during code reviews, IDE usage, and JDK upgrades. Shorter syntax does not inherently improve performance or security.

When targeting **Java 24**, you must accept preview status and configure compile/runtime flags accordingly. When the deployment target is **Java 25 or a newer supported release**, recompile with the target release and use the **final** status—do not retain preview flags just because a Java 24 tutorial includes them. All other APIs in a project (e.g., Structured Concurrency, Vector API) must still be evaluated individually for their own status, not inferred from `import module`.

## 8. Testing and Upgrade Checklist

1. **Lock the JDK:** verify `java --version` and `javac --version` in the terminal, IDE, and CI. Check the deployment runtime independently of the compiler.
2. **Verify feature status:** Java 23 = JEP 476 (first preview); Java 24 = **JEP 494 (second preview)**; Java 25 = **JEP 511 (final)**.
3. **Compile for the right version:** with JDK 24, use `javac --enable-preview --release 24 File.java`; when running preview classes, use `java --enable-preview ClassName`.
4. **Verify modules:** inspect `module-info.java`, `requires`/`requires transitive`, package `exports`, module path, and `--add-modules` if a module is unresolved.
5. **Check for name collisions:** rebuild files using multiple module imports; replace ambiguous simple names with `import package.Type;` or fully qualified names.
6. **Switch JDKs:** recompile on the new release, review the target release specification/Javadoc, run unit/integration tests, and remove `--enable-preview` if no other preview features remain in the application.
7. **Review project structure:** `import module` does not replace dependency declarations in Maven/Gradle, `module-info.java`, `jlink`, or library compatibility checks.

## 9. Official Documentation

- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): design goals, rationale for changes from Java 23, and examples in JDK 24.
- [JLS Java 24 — Module Import Declarations (Second Preview), §6.4.1 and §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): normative rules on scope, shadowing, `requires transitive`, and readability.
- [Oracle Java 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): explanations and examples for `java.base`, `java.sql`, `java.se`, and name collisions.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): how to enable `--enable-preview` at compile time and runtime.
- [Oracle JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): JEP 494 changes in release 24.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) and [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): verification that the feature is finalized in Java 25 and reference during upgrades.
