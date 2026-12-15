# Using Module Imports in Unnamed Module Code

## Objectives

After this lesson, you will be able to:

1. Explain what an **unnamed module** is and why Java code placed on the **classpath** can still use `import module ...;`.
2. Use a single `import module M;` declaration to reference `public` types exported by module `M` and its `transitive` dependency modules.
3. Run Java 24 examples using **JEP 494 (Second Preview)** correctly, especially when the module to be imported is not automatically resolved.
4. Distinguish **type name imports**, **module resolution**, **module readability**, and **dependency declarations via `requires`**.
5. Transition to **JDK 25+**, where this feature was standardized through **JEP 511** and no longer requires a dedicated preview flag for module imports.

> **Feature status as of November 2026:** `import module` was first previewed in JDK 23 (JEP 476), refined in **JDK 24 with JEP 494**, and **became a standard feature in JDK 25 (JEP 511)**. For new projects, use a vendor-supported LTS JDK release such as JDK 25. JDK 24 is a non-LTS release whose regular update cycle has ended; the commands with `--enable-preview` below are for learning or maintaining code specifically targeting version 24. Module import syntax remains applicable knowledge in modern Java.

This topic is part of the **Module Imports** section of the `JAVA_VERSION_JAVA24` learning module. It helps use APIs available in JDK 24 (including Java Collections, Streams, and the Class-File API in `java.base`) with concise code, as well as modular libraries. `import module` only affects how **type names are referenced in source code**: it does not enable Stream Gatherers, virtual thread optimizations, AOT, or post-quantum cryptography mechanisms, and it does not determine which APIs are finalized.

## 1. What Code Belongs to the Unnamed Module?

The Java Platform Module System (JPMS) supports:

- **Named modules**: code associated with a named module, typically declared in a `module-info.java` file.
- **Unnamed modules**: code that does not belong to a named module, such as classes placed on the **classpath**. At runtime, each class loader has an unnamed module; classes defined by that class loader outside any named module belong to its unnamed module.

Example of a small single-file project:

```text
demo/
└── ModuleImportsDemo.java
```

If this file is compiled and run on the classpath **without `module-info.java`**, the program executes in the unnamed module. You can verify this at runtime with:

```java
public class CheckModule {
    public static void main(String[] args) {
        Module ownModule = CheckModule.class.getModule();
        System.out.println("isNamed = " + ownModule.isNamed());
        System.out.println("name = " + ownModule.getName());
    }
}
```

Compile and run normally:

```bash
javac CheckModule.java
java -cp . CheckModule
```

Expected output:

```text
isNamed = false
name = null
```

> **Remember:** `unnamed module` does not mean Java 9+ disabled JPMS. It is still a module at runtime, just unnamed and without `requires` declarations via `module-info.java`. For classpath compatibility, the unnamed module **reads all resolved named modules** in the current module configuration; this does not mean every module sitting on disk is automatically resolved.

### Distinguishing Three Locations of Code and Libraries

| Where is code placed? | Relation to JPMS | Notes on using `import module` |
|---|---|---|
| Application classes on `--class-path` / `-cp` | Belong to the unnamed module | Can use `import module ...;`; **no need** to create `module-info.java`. |
| Library JAR on `--module-path` | Can be a named module, including automatic modules | Requires an observable and **resolved** module name; often needs `--add-modules` when the app runs in the unnamed module. |
| Library JAR only on the classpath | Classes belong to the unnamed module | **Cannot** import the whole JAR via `import module some.jar;`, because the classpath does not create a corresponding named module. Use normal `import package.Type` or move the library to the module path with a defined module name. |

## 2. What Does `import module` Actually Do?

Syntax:

```java
import module java.base;
```

Compared to:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
```

the declaration `import module java.base;` allows using short names for many **public** types exported from packages belonging to the `java.base` module—for example `List`, `Map`, `Stream`, `Path`, `IOException`, and `ClassFile` (JDK 24's standard Class-File API).

The exact scope of a module import is the top-level `public` types in:

1. Packages that the imported module **`exports` to the source code's module**.
2. Packages `exports`ed from other modules that the source code reads through **`requires transitive`** dependency chains of the imported module.

It does not import `static` class members, does not automatically import packages that are `opens` without `exports`, does not break JPMS access boundaries, and does not pull in every library installed on the machine.

| Concept | Effect | Illustrative Syntax |
|---|---|---|
| `import package.Type;` | Allows writing the short name of **one type**. | `import java.util.List;` |
| `import package.*;` | Allows writing short names of accessible types in **one package**. | `import java.util.*;` |
| `import module M;` | Allows writing short names of public types exported from **multiple packages** of the module and its transitive dependencies. | `import module java.base;` |
| `requires M;` | Declares a module dependency/read edge in a **named module's `module-info.java`**. | `requires java.sql;` |
| `--add-modules M` | Adds a module to the **root modules** set for resolution at compile/run time. | `--add-modules java.se` |

**Core rule:** `import` resolves **type names in source code**; it **does not replace** `--module-path`, `--add-modules`, Maven/Gradle dependencies, or `requires`. For the unnamed module, `requires` is not syntax you write at the top of a Java class: it is a directive valid only inside a named module declaration.

## 3. Immediate Runnable Example in the Unnamed Module on Java 24

Create **`ModuleImportsDemo.java`** (without creating `module-info.java`):

```java
import module java.base;

public class ModuleImportsDemo {
    public static void main(String[] args) {
        List<String> topics = List.of("streams", "class-file", "threads");

        Map<String, Integer> lengths = topics.stream()
            .collect(Collectors.toMap(Function.identity(), String::length));

        lengths.forEach((topic, length) ->
            System.out.println(topic + " -> " + length));

        System.out.println("Module cua ung dung: "
            + ModuleImportsDemo.class.getModule().getName());
    }
}
```

In a file without `import module java.base;`, you would need explicit imports for `java.util.List`, `java.util.Map`, `java.util.stream.Collectors`, and `java.util.function.Function`.

**With JDK 24**, verify your environment, then compile and run:

```bash
java --version
javac --version

javac --enable-preview --release 24 ModuleImportsDemo.java
java --enable-preview -cp . ModuleImportsDemo
```

All Java commands above must come from **JDK 24**; both `java --version` and `javac --version` must begin with `24`. The program prints topic/length pairs; output order from `Map` is not guaranteed. The last line prints `null`, because the application class belongs to the unnamed module.

You can use JDK 24's single-file source execution mode:

```bash
java --enable-preview --source 24 ModuleImportsDemo.java
```

On **JDK 25+**, this feature is standardized:

```bash
javac ModuleImportsDemo.java
java -cp . ModuleImportsDemo

# Or run directly:
java ModuleImportsDemo.java
```

You do not need to enable preview just for using `import module`. If the same file uses **another feature that is still preview in the active JDK**, you still must enable preview as required by that feature.

## 4. Importing a Module with Transitive Dependencies: `java.sql`

JPMS allows a named module to declare `requires transitive` to expose dependencies on other modules publicly. In JDK 24, module `java.sql` transitively depends on modules such as `java.logging` and `java.xml`.

Create **`SqlImportsDemo.java`**:

```java
import module java.sql;

public class SqlImportsDemo {
    public static void main(String[] args) {
        System.out.println(SQLException.class.getModule().getName());
        System.out.println(Logger.class.getModule().getName());
        System.out.println(Document.class.getModule().getName());
    }
}
```

The short names used are:

- `SQLException` in package `java.sql` (module `java.sql`).
- `Logger` in package `java.util.logging` (module `java.logging`).
- `Document` in package `org.w3c.dom` (module `java.xml`).

All three types can appear in a file without `module-info.java` thanks to the module import and public transitive dependencies.

Run on JDK 24:

```bash
javac --enable-preview --release 24 SqlImportsDemo.java
java --enable-preview -cp . SqlImportsDemo
```

Output:

```text
java.sql
java.logging
java.xml
```

Direct source execution:

```bash
java --enable-preview --source 24 SqlImportsDemo.java
```

The example only references **API types**; it **does not require a database connection**, a JDBC driver, or creating a `Connection`.

> **Transitive limits:** `import module java.sql;` does not automatically import types from every module that `java.sql` or the runtime can read. The import scope depends strictly on `requires transitive` edges in the module graph and `exports` conditions. If a type resides in an unexported package or belongs only to a regular `requires` dependency, you must import the appropriate module/package and ensure it is resolved.

## 5. Special Case: `java.se` and `--add-modules`

`java.se` is an **aggregator module** representing the Java SE API set. It exports no packages itself; instead, it has `requires transitive` edges to standard modules. Starting in JDK 24, it also has `requires transitive java.base`, allowing:

```java
import module java.se;
```

to bring into scope the public types of the **entire Java SE API** exported by these modules, provided the necessary modules are resolved. This was a change in the JEP 494 second preview and remains valid after JEP 511 standardization.

Create **`SeImportsDemo.java`**:

```java
import module java.se;
import java.util.List; // Explicitly pick java.util.List to avoid conflict with java.awt.List.

public class SeImportsDemo {
    public static void main(String[] args) {
        List<String> values = List.of("A", "B");
        System.out.println("So phan tu: " + values.size());
        System.out.println("SQL API: " + SQLException.class.getModule().getName());
        System.out.println("Desktop API: " + Frame.class.getModule().getName());
    }
}
```

**On JDK 24**, use:

```bash
javac --enable-preview --release 24 --add-modules java.se SeImportsDemo.java
java --enable-preview --add-modules java.se -cp . SeImportsDemo
```

Or run source directly:

```bash
java --enable-preview --source 24 --add-modules java.se SeImportsDemo.java
```

**On JDK 25+**, the syntax needs no preview flag:

```bash
javac --add-modules java.se SeImportsDemo.java
java --add-modules java.se -cp . SeImportsDemo
```

Why add `--add-modules java.se`? Per Oracle documentation, the `java.se` module **is not in the default root modules set when code runs in the unnamed module**. Having the module exist in the JDK is not enough; the compiler and runtime must **resolve** it. `--add-modules java.se` does this explicitly at both stages.

**Note:** A runtime image built with `jlink` might not contain all Java SE modules. If `java --list-modules` does not list `java.se` or a module your program needs, adding `--add-modules` cannot conjure the missing module; you need a runtime/JDK containing that module.

## 6. Third-Party Libraries on the Module Path

Module imports also work from an application **without `module-info.java`** when a library has a valid module name. Suppose you have a **modular** JAR (or an automatic module with a stable name) of a library, and verified its true module name is `com.example.analytics`.

This is a **command template**, not an immediately runnable example unless the library is installed:

```java
import module com.example.analytics;

// Inside an application Java class, you can use short names
// of public types exported by module com.example.analytics.
```

With the library in `libs/`, on JDK 24:

```bash
javac --enable-preview --release 24 \
  --module-path libs --add-modules com.example.analytics \
  -d out src/Client.java

java --enable-preview \
  --module-path libs --add-modules com.example.analytics \
  -cp out Client
```

On Windows PowerShell, enter each command on **one line** or use PowerShell's line-continuation syntax; the `\` above is a POSIX shell line-continuation character, not PowerShell's.

On JDK 25+, drop `--enable-preview` and `--release 24` if no other preview features are used, keeping `--module-path`, `--add-modules`, and the application classpath as appropriate.

Checklist before applying:

1. Find the actual module name with `jar --describe-module --file libs/library-name.jar` or vendor documentation; **do not guess** the module name from the JAR file name.
2. Ensure the module is visible on the module path and has `exports` packages; `opens` is only for reflective access and does not replace `exports`.
3. Use `--add-modules com.example.analytics` if the application is in the unnamed module and the module on the module path is not resolved by default.
4. Keep classpath/module path and library versions consistent across `javac`, `java`, IDE, CI, and build tools.

If a library is **only** on the classpath, no module name exists for `import module com.example.analytics;`. Use `import com.example.analytics.SomeType;` according to the actual package. For automatic module libraries, a derived name may change when the author replaces the JAR with an explicit module; for long-term projects, rely on published module names and test compatibility during upgrades.

## 7. Resolving Type Name Conflicts

Importing multiple modules simultaneously can introduce colliding class names. In JDK 24:

```java
import module java.base;
import module java.desktop;

// List<String> items; // Error: both java.util.List and java.awt.List are named List.
```

There are two clear ways to resolve this:

**Approach A: import the specific type, preferred for projects needing clarity.**

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ChooseList {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        java.awt.List visualList = new java.awt.List();
        System.out.println(names.size() + visualList.getItemCount());
    }
}
```

Here `java.util.List` is a **single-type import**, so it beats the `List` names brought in by module imports; `java.awt.List` can still be referenced by its fully qualified name.

**Approach B: import a specific package on demand.**

```java
import module java.base;
import module java.desktop;
import java.util.*;

public class ChooseList2 {
    List<String> names = List.of("A", "B");
}
```

Starting with **JEP 494 in JDK 24**, `import java.util.*;` is allowed to **shadow** same-named types coming from `import module`. This rule continues in JDK 25's JEP 511. However, if multiple colliding names come from packages at the same precedence level, declare `import package.Type;` explicitly or use fully qualified names rather than relying on declaration order.

Do not mechanically put `import module java.se;` in every file: the number of colliding type names can grow, and package export changes across modules could affect name resolution during upgrades.

## 8. Verification and Upgrade Workflow

### On JDK 24: Check Both Preview and the Module Graph

```bash
java --version
javac --version
java --list-modules
java --describe-module java.sql
java --describe-module java.se
```

- Both version commands must display **24**.
- `--list-modules` shows modules **present in the runtime image**, which does not mean every listed module is resolved for your program.
- `--describe-module` lets you inspect actual `exports` and `requires transitive`.
- If using module imports from the module path or `java.se`, configure resolution with `--add-modules` in the necessary compile/run commands.
- For compiled class files using Java 24 previews, run `java --enable-preview`; for Java 24 source execution, use `java --enable-preview --source 24`.

### When Upgrading to Java 25+

| Aspect | JDK 24 | JDK 25+ |
|---|---|---|
| Specification | JEP 494 — **Second Preview** | JEP 511 — **Standardized** |
| Import syntax | `import module java.base;` | **Unchanged** |
| Compilation | `javac --enable-preview --release 24 File.java` | `javac File.java` |
| Running class | `java --enable-preview File` | `java File` |
| Modules outside default roots | Still requires `--add-modules M` | **Still requires** `--add-modules M` if the module is unresolved |
| Functional scope | Imports exported type names and transitive dependencies | **Largely unchanged** |

Dropping `--enable-preview` is only valid when **no other preview features are used**. When a project upgrades from Java 24 to a current release, recompile, run tests, verify the actual resolved modules, and test library/module-path behavior. Do not rely on re-running Java 24 preview class files on a newer JVM without recompiling.

## 9. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `import module` fails with preview disabled on JDK 24 | Preview was not enabled during compilation. | `javac --enable-preview --release 24 ...` or run the file with `java --enable-preview --source 24 ...`. |
| `module not found: java.se` or types unseen when importing `java.se` | Module is unresolved or runtime lacks the module. | Add `--add-modules java.se`; check `java --list-modules`. |
| Library module exists in `libs` but cannot be imported | JAR on the wrong path, module unresolved, or wrong module name. | Check `jar --describe-module`, use `--module-path` and `--add-modules` consistently. |
| Cannot access `internal.Type` despite `import module M;` | Package is not `exports`ed to the current module or type is not public. | Use exported APIs from the module; do not treat module imports as a way to bypass encapsulation. |
| `reference to List is ambiguous` | Both `java.util.List` and `java.awt.List` are in scope. | `import java.util.List;` or write `java.util.List` and `java.awt.List` in full. |
| App runs in IDE but fails in terminal | Mismatched JDK, preview flags, module path, classpath, or `--add-modules`. | Align compile/run settings across environments and verify the actual JDK. |
| JDK 25+ errors when attempting `javac --enable-preview --release 24` | Preview can only be enabled for the **current compiler version**. | Use the JDK 24 compiler to maintain version 24; when upgrading, recompile on the new JDK without preview for module imports. |

## 10. Self-Check Exercises

1. Compile and run `ModuleImportsDemo.java` on JDK 24 with preview enabled. Remove the `import module java.base;` line and observe which types require explicit imports.
2. Run `SqlImportsDemo.java` and confirm that the three modules `java.sql`, `java.logging`, and `java.xml` print correctly.
3. Use `java --describe-module java.sql` to verify `requires transitive` relationships; explain why a single `import module java.sql;` allows using types from other modules.
4. Create `SeImportsDemo.java` and try omitting `--add-modules java.se`; record JDK 24's diagnostic before adding the flag back.
5. Run `ChooseList.java` to explain why `import java.util.List;` resolves the name conflict.
6. Move the `ModuleImportsDemo.java` example to JDK 25+ and remove preview flags while keeping `import module java.base;`.

### Completion Checklist

- [ ] Can distinguish classpath/unnamed module code from a named module.
- [ ] Understands `import module` only assists with type name usage and respects `exports`/the `requires transitive` graph.
- [ ] Knows when `--module-path` and `--add-modules` are required, especially with `java.se`.
- [ ] Can resolve `List` conflicts across packages using explicit imports.
- [ ] Compiled JDK 24 examples properly with `--enable-preview --release 24`.
- [ ] Knows `import module` is a standard feature on JDK 25+ (JEP 511) and has an appropriate upgrade plan.

## Official References

1. [Oracle Java 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): semantics, examples, type conflicts, and `java.se` notes in the unnamed module.
2. [Java SE 24 — Preview specification for module imports (JLS)](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): `exports`, `requires transitive`, shadowing, and import rules.
3. [Oracle Java 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): preview compile/run flags and version-switching constraints.
4. [Oracle Java 24 — `java` launcher](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): single-file source execution mode, `--add-modules`, and the unnamed module.
5. [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): standardized syntax from Java 25.
6. [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): records JEP 511 becoming a permanent feature in Java 25.
7. [dev.java — Code on the Class Path: The Unnamed Module](https://dev.java/learn/organizing/modules/unnamed-module/): unnamed module behavior, module resolution, and root modules.
