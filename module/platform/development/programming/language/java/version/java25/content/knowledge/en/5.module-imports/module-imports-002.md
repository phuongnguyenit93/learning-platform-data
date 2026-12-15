# Module Import Syntax and Example of Importing Types from java.base

> **Chapter:** Module import  
> **Version:** Java 25 — **Module Import Declarations (JEP 511)** is an official language feature; `--enable-preview` is not required.  
> **Goal:** Know how to write `import module java.base;`, use types from multiple `java.base` packages, understand import scope, name-conflict precedence, and the relationship with the Java Platform Module System (JPMS).

## 1. Why Does Java 25 Have Module Import?

A modern Java program often uses APIs from multiple packages simultaneously:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
~~~

Although these types sit in different packages, they all belong to the **system module `java.base`**. Java 25 lets you write one declaration:

~~~java
import module java.base;
~~~

After this declaration, you can use short names like `LocalDate`, `List`, `Map`, `Function`, `Collectors`, `Stream`, and `TreeMap` without importing each type or each package individually.

**Key point:** This is a way to **import type names for writing source code**, not an action that downloads libraries, installs packages, or automatically grants access to every internal JDK API.

The feature evolved through earlier preview releases and **was finalized in Java 25 under JEP 511**. With JDK 25, use the official syntax shown in this lesson; do not use JDK 23/24 preview instructions as the current workflow.

### Expected outcomes

After this lesson, learners can:

1. Distinguish module import, package import, single-type import, and `requires`.
2. Compile an ordinary class using `import module java.base;` with types from at least three different packages.
3. Explain why `import module java.base;` does not mean every module in the JDK is imported.
4. Resolve colliding type names when importing multiple modules, such as `java.util.List` and `java.awt.List`.
5. Understand the difference between an ordinary Java class and a Java 25 **compact source file** with respect to `java.base`.

## 2. Standard Syntax of Module Import

Grammar per **Java Language Specification 25, §7.5.5**:

~~~java
import module module.name;
~~~

Examples:

~~~java
import module java.base;
import module java.sql;
~~~

Explanation:

| Component | Meaning |
|---|---|
| `import` | Begins a name-import declaration in the current compilation unit |
| `module` | Indicates that the imported target is a **module**, not a package |
| `java.base` | Module name present in the JDK; distinct from a package name—`java.base` is not a package path for `import java.base.*` |
| `;` | Terminates the declaration according to Java syntax |

A **single-module-import declaration** imports on demand the **`public` top-level types** from:

- Packages that the specified module **exports** to the module being compiled.
- Packages exported by other modules that the module being compiled can read through module readability relations stated in the JLS; as a result, module import can include APIs from relevant transitive dependencies.

Therefore, `import module M;` **does not mean importing every class** in the JAR/JMOD of `M`: unexported packages, inaccessible types, and internal types do not automatically become public API.

### Where to place the declaration

In an **ordinary compilation unit**, the typical order is:

~~~java
package com.example.demo;

import module java.base;
import java.util.UUID;

public class Example {
    // ...
}
~~~

The `package` declaration (if present) precedes the `import` declarations; the `import` declarations precede file-level class/interface/record declarations. `import module` can coexist with single-type imports, package-on-demand imports, or static imports.

**Scope:** an import declaration applies only within the **Java source file containing it** (*compilation unit*). Importing a module in `A.java` does not automatically bring short names into effect in `B.java`, even if both files are in the same package.

### Import is “on demand”

Declaring `import module java.base;` allows the compiler to resolve type names that are used; it does not create variables or objects or initialize every class in `java.base`. It also **does not turn all packages in the module into application packages**.

## 3. Familiar Packages Provided by java.base

`java.base` is the foundational module on which every Java module implicitly depends. It provides many widely used APIs:

| Package exported by `java.base` | Types usable via module import | Example usage |
|---|---|---|
| `java.lang` | `String`, `Math`, `Runtime`, `IO` | Core types and console I/O |
| `java.util` | `List`, `Map`, `Set`, `Optional`, `TreeMap` | Collections |
| `java.util.function` | `Function`, `Predicate`, `Consumer` | Functions and lambdas |
| `java.util.stream` | `Stream`, `Collectors` | Stream data processing |
| `java.time` | `LocalDate`, `Instant`, `Duration` | Date/time |
| `java.nio.file` | `Path`, `Files` | Working with paths/files |
| `java.io` | `IOException`, `InputStream` | I/O streams |
| `java.net` | `URI`, `Socket` | Basic networking |
| `java.security` | `MessageDigest`, `SecureRandom` | Security APIs |
| `javax.crypto` | `Cipher`, `Mac` | JDK cryptographic APIs |

**Note on module partitioning:** `java.net.http.HttpClient` belongs to **`java.net.http`**, not `java.base`. `java.sql.Connection` belongs to **`java.sql`**; `java.awt.List` belongs to **`java.desktop`**. To use types from those modules, the program must be able to read the corresponding module and have the appropriate import.

`java.lang` is already **implicitly imported into every Java file**, including ordinary source files. Thus, using `String` or `Math` without `import module java.base;` is not proof that module import is working. Try names like `List`, `Stream`, `Collectors`, `Function`, or `LocalDate`.

## 4. Example 1 — Importing Multiple Packages with One Line

Create `BaseImportDemo.java` (an ordinary source file; no complex project structure needed yet):

~~~java
import module java.base;

public class BaseImportDemo {

    public static void main(String[] args) {
        Map<String, Long> frequencies = Stream
                .of("java", "module", "java")
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        TreeMap::new,
                        Collectors.counting()));

        LocalDate releaseDate = LocalDate.of(2025, 9, 16);
        Path documentPath = Path.of("docs", "notes.txt");

        System.out.println(frequencies);
        System.out.println(releaseDate);
        System.out.println(documentPath.getFileName());
    }
}
~~~

In the example:

- `Map` and `TreeMap` come from `java.util`.
- `Stream` and `Collectors` come from `java.util.stream`.
- `Function` comes from `java.util.function`.
- `LocalDate` comes from `java.time`.
- `Path` comes from `java.nio.file`.
- `String` and `System` belong to `java.lang` and are always available.

Run in the directory containing `BaseImportDemo.java` with JDK 25:

~~~bash
java --version
javac --version
javac BaseImportDemo.java
java BaseImportDemo
~~~

Output:

~~~text
{java=2, module=1}
2025-09-16
notes.txt
~~~

`TreeMap` preserves key order so the first line has deterministic output, independent of `HashMap`'s default iteration order. `Path.getFileName()` prints only `notes.txt`, so the example does not depend on Windows or Unix path separators.

**What to observe:** with only **one import declaration**, types from five packages can be used by simple name. There is no need to add `--enable-preview` because module import is already an official feature in Java 25.

### Running the source file directly (source-file mode)

If you do not want to produce class files first, the Java launcher supports:

~~~bash
java BaseImportDemo.java
~~~

This command compiles and runs the source code directly in source-file mode. Import rules do not differ from running `javac` and then `java BaseImportDemo`. If old class files exist in the directory, pick one execution method explicitly when comparing results to avoid confusion.

## 5. Example 2 — Comparing Four Import Styles

To use `List` and `Collectors`, you can write any of the following ways.

### A. Single-type import: specify each type explicitly

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class ExactImports {
    static void main() {
        List<String> values = Stream.of("A", "B").toList();
        System.out.println(values.stream().collect(Collectors.joining(",")));
    }
}
~~~

Pros: readers looking at the imports immediately see where each type comes from; low risk of collision. Cons: many lines when an application needs numerous types from packages of the same module.

### B. Package-on-demand import: import only one package

~~~java
import java.util.*;
import java.util.stream.*;

class PackageImports {
    static void main() {
        List<String> values = Stream.of("A", "B").toList();
        System.out.println(values);
    }
}
~~~

`import java.util.*;` does **not** import types from the subpackage `java.util.stream`; hence `import java.util.stream.*;` is still needed. Dots in package names do not create a recursive mechanism.

### C. Module import: import public exported types from a module

~~~java
import module java.base;

class ModuleImports {
    static void main() {
        List<String> values = Stream.of("A", "B").toList();
        System.out.println(values);
    }
}
~~~

With `java.base`, one line replaces multiple package imports. This is the advantage of JEP 511 in programs using many parts of a module's API.

### D. Fully qualified name: no import needed

~~~java
class QualifiedNames {
    static void main() {
        java.util.List<String> values =
                java.util.stream.Stream.of("A", "B").toList();
        System.out.println(values);
    }
}
~~~

Writing fully qualified names is useful when you want to avoid ambiguity; in return, the code is longer. **Module import only allows using simple names; it does not change the true identity of a type.**

### Decision table

| Style | Coverage | Strengths | Limitations |
|---|---|---|---|
| `import java.util.List;` | One specific type | Explicit, avoids conflicts | Can take many lines |
| `import java.util.*;` | Accessible types in one package | Concise when using many types from the same package | Does not include subpackages |
| `import module java.base;` | Public top-level types in exported packages (and transitively readable scope) | Very concise when using multiple packages | Easier for names to collide as scope widens |
| `java.util.List` | Type referenced by full name | Unambiguous | Longer in source |

There is no rule forcing every Java 25 project to switch from explicit imports to module imports. For public libraries or large codebases, many teams still prefer single-type imports so IDEs, reviewers, and style rules can easily identify dependencies.

## 6. Example 3 — Module Import Does Not Import Static Methods

Module import brings **type names** into scope; it does not automatically import all static methods or fields of those types.

Valid example:

~~~java
import module java.base;

class StaticMethods {
    static void main() {
        List<String> words = List.of("one", "two");
        System.out.println(words);
        IO.println("Hello Java 25");
    }
}
~~~

Points to note:

- `List.of(...)` uses the imported **type name `List`** and calls the static method through the type name.
- `System.out.println(...)` and `IO.println(...)` both use a **type name** as the qualifier.
- Writing bare `of("one", "two")` or `println("Hello")` in this class is **invalid** without a corresponding method in scope or a specific static import.

If you really want to call `emptyList()` without writing `Collections.`, use a separate static import:

~~~java
import module java.base;
import static java.util.Collections.emptyList;

class StaticImportExample {
    static void main() {
        List<String> words = emptyList();
        System.out.println(words.isEmpty());
    }
}
~~~

Output is `true`. `import module java.base;` and `import static ...;` solve **two different needs**.

## 7. Example 4 — Name Collisions When Importing Multiple Modules

An important characteristic of the *on demand* mechanism: **two modules may export types from different packages that share the same simple name**.

- `java.util.List`: interface in the Collection API, belonging to `java.base`.
- `java.awt.List`: GUI component, belonging to `java.desktop`.

Create `AmbiguousList.java` to observe the error (intentionally **does not compile**):

~~~java
import module java.base;
import module java.desktop;

class AmbiguousList {
    static void main() {
        List<String> words = List.of("A", "B"); // Error: List is ambiguous
        System.out.println(words);
    }
}
~~~

Compile:

~~~bash
javac AmbiguousList.java
~~~

The compiler reports that the reference to `List` is ambiguous between `java.util.List` and `java.awt.List`; exact error wording may vary by JDK build. This is a **compile-time** name-resolution error, not an error that only appears at runtime.

### Resolution 1: explicit single-type import

Change to:

~~~java
import module java.base;
import module java.desktop;

import java.util.List;

class AmbiguousList {
    static void main() {
        List<String> words = List.of("A", "B");
        System.out.println(words);
    }
}
~~~

The single-type import `import java.util.List;` takes precedence over types of the same name imported *on demand*, so the short name `List` refers to `java.util.List`. Output:

~~~text
[A, B]
~~~

### Resolution 2: write the fully qualified name

You can omit the single-type import and write:

~~~java
import module java.base;
import module java.desktop;

class QualifiedList {
    static void main() {
        java.util.List<String> words = java.util.List.of("A", "B");
        System.out.println(words);
    }
}
~~~

This approach is clearest when in the same file you need to use **both** `java.util.List` and `java.awt.List` simultaneously.

### Other collisions

In Java 25, `java.base` also contains `java.lang.classfile.Label`, while `java.desktop` has `java.awt.Label`. When importing both modules, using the simple name `Label` can also be ambiguous.

Important: **declaring two module imports does not immediately cause an error**; an error occurs when a simple name actually used cannot be uniquely resolved under name-resolution rules. It is usually good practice to explicitly import types prone to name collisions.

## 8. Module Import and JPMS: Not Synonymous with `requires`

Java has two mechanisms that both include the word “module” yet serve completely different purposes.

| Syntax | Where written? | Purpose |
|---|---|---|
| `import module java.base;` | `.java` file using types | Allows using simple names of public top-level types in exported packages |
| `requires java.sql;` | `module-info.java` | Declares that the current module **reads/depends on** module `java.sql` |
| `exports com.example.api;` | `module-info.java` | Exposes a package of the current module to other modules |
| `import java.sql.Connection;` | `.java` file using types | Imports one specific type |

According to the JLS, `import module M;` is only valid when module `M` **is read by the current module**. The import declaration **does not automatically add a `requires` relationship**.

### The case of `java.base`

Every Java module implicitly reads `java.base` (aside from `java.base`'s own special mechanism). Therefore, in ordinary Java source you can write:

~~~java
import module java.base;
~~~

without also declaring `requires java.base;` in `module-info.java`. Adding `requires java.base;` solely to use module import is unnecessary.

### The case of another module: `java.sql`

Suppose your project is the **named module** `com.example.report`:

~~~text
src/
└── com.example.report/
    ├── module-info.java
    └── com/
        └── example/
            └── report/
                └── Report.java
~~~

File `module-info.java`:

~~~java
module com.example.report {
    requires java.sql;
}
~~~

File `Report.java`:

~~~java
package com.example.report;

import module java.sql;

public class Report {
    public static void main(String[] args) {
        SQLException error = new SQLException("demo");
        System.out.println(error.getMessage());
    }
}
~~~

Compile and run with JDK 25 from the directory containing `src`:

~~~bash
javac -d out --module-source-path src -m com.example.report
java --module-path out -m com.example.report/com.example.report.Report
~~~

Output:

~~~text
demo
~~~

The example uses `SQLException` from package `java.sql` without writing `import java.sql.SQLException;`. Because of `requires java.sql;`, module `com.example.report` reads `java.sql`.

If you remove `requires java.sql;`, do not expect `import module java.sql;` to create the dependency automatically. The compiler may report that the module is not read or visible. For modules other than `java.base`, exactly which modules are read and resolved also depends on module path configuration, transitive dependencies, and how the application is launched.

**Note:** A module import can also include types from transitively required modules (for example via `requires transitive`), if the module being compiled reads those modules. This is an important rule when importing aggregator modules or modules whose APIs depend on types from other modules. Do not interpret `import module M;` simply as “import every class in M's JAR file.”

## 9. Compact Source Files in Java 25 Implicitly Import `java.base`

In Java 25, **compact source files and instance main methods (JEP 512)** are also an official feature.

A **compact source file** does not declare a top-level class in the traditional way and instead lets you write `void main()` directly. Under **JLS 25 §7.3**, every compact compilation unit **implicitly imports `java.base` via the module import mechanism** — equivalent to having:

~~~java
import module java.base;
~~~

at the top of the file. Therefore, the following compact file **does not need an import line**.

Save as `CompactModuleDemo.java`:

~~~java
void main() {
    List<String> words = List.of("java", "25");
    Map<String, Integer> scores = Map.of("module", 1);

    IO.println(words);
    IO.println(scores.get("module"));

    Stream.of("compact", "source").forEach(IO::println);
}
~~~

Run:

~~~bash
java CompactModuleDemo.java
~~~

Output:

~~~text
[java, 25]
1
compact
source
~~~

Explanation:

- `List` and `Map` come from `java.util`; `Stream` comes from `java.util.stream`; they are available thanks to the **implicit module import**.
- `IO` is the `java.lang.IO` class in Java 25; calling `IO.println(...)` is the explicit way to invoke it.
- The `println` method is **not implicitly static-imported** into the file; referencing `IO::println` via the class name remains valid.

**Difference from an ordinary source file:** In a file containing `class BaseImportDemo`, Java automatically imports `java.lang.*`, but does not automatically import all of `java.base`. In a compact source file, all public top-level types from packages exported by `java.base` can be used by simple name without an explicit module import declaration.

If you add `import module java.base;` to a compact source file, it is unnecessary for importing types from `java.base`; the implicit declaration already handles it.

## 10. What Module Import Does Not Do

The table below helps avoid misunderstandings about this Java 25 feature.

| Misconception | Actual Truth |
|---|---|
| `import module java.base;` “enables” all JDK modules | Only imports types within exported packages of `java.base` and relevant module readability |
| Module import lets you call the static method `println()` directly | Only brings type names into scope; static imports must be declared separately if needed |
| `import module M;` is equivalent to `requires M;` | Import handles type names; `requires` handles module readability |
| One `import module` applies to the whole package of a project | Scope is limited to the compilation unit containing the declaration |
| Import includes all internal classes in `jdk.internal.*` | Only accessible types from exported packages per JPMS |
| `import module java.base;` lets you immediately write `HttpClient` | `HttpClient` in `java.net.http` belongs to another module |
| `import module java.base;` is preview syntax in Java 25 | The feature was finalized in Java 25; `--enable-preview` is not needed |
| Module import is required to use `String` and `Math` | Public types in `java.lang` are already implicitly imported |
| Importing multiple modules always causes a compiler error | Errors occur only when a used simple name cannot be uniquely resolved or another rule is violated |
| `import java.util.*;` already includes `java.util.stream` | Package-on-demand import does not automatically descend into subpackages |
| Having an import means classes are already initialized/preloaded | Import is a source name-resolution mechanism; it does not create objects or execute code |

## 11. Troubleshooting When Experimenting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Compiler does not understand `import module java.base;` | Compiling with an older JDK or `--release` below 25 | Check `javac --version`, Maven/Gradle toolchain, and language level |
| IDE flags an error in red, but CLI `javac` succeeds | IDE/project language level is lower than JDK 25 | Update the JDK SDK/language level and supporting plugins |
| `reference to List is ambiguous` | Importing `java.base` and `java.desktop` brings two `List` types into scope | Add `import java.util.List;` or use the fully qualified name |
| `cannot find symbol: HttpClient` | `HttpClient` belongs to `java.net.http`, not `java.base` | Use `import java.net.http.HttpClient;` or the appropriate module import and ensure readability |
| `package ... is not visible` | Named module does not `requires` the module containing the type, or package is not exported | Check `module-info.java`, module path, visibility/exports |
| `module ... is not read` | Module import does not replace `requires` | Declare the appropriate module dependency in the descriptor |
| `cannot find symbol: println` | Confusing module import with static import | Use `IO.println(...)`, `System.out.println(...)`, or the proper static import |
| `cannot find symbol: Stream` despite `import java.util.*;` | `Stream` is in subpackage `java.util.stream` | Add `import java.util.stream.Stream;` or `import module java.base;` |
| Code compiles, but an old class runs | Not recompiled or classpath points to an older build | Recompile and run the right file/class |
| `error: release version 25 not supported` | `javac` is older than version 25 | Align runtime JDK, compiler, and build tools |
| `import java.base.*;` is invalid | `java.base` is a **module** name, not a package | Write `import module java.base;` |

Quick workflow:

~~~bash
java --version
javac --version
javac BaseImportDemo.java
java BaseImportDemo
~~~

If CLI works while the IDE/build does not, check the runtime JDK and compiler selected by the IDE/Maven/Gradle first. Do not fix it by turning on preview on JDK 25; that is unnecessary for a finalized feature.

### Checking which module contains a package

On JDK 25, you can inspect standard module information using:

~~~bash
java --describe-module java.base
java --describe-module java.sql
java --describe-module java.net.http
~~~

The output lists exported packages and dependencies of each module. `java --describe-module` is solely for **inspecting the module descriptor**; it does not add imports or modify source. This helps avoid wrongly guessing that every `java.*` API belongs to `java.base`.

## 12. Practice Exercises

### Exercise A — Shortening imports

Initial code:

~~~java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class ExerciseA {
    static void main() {
        String joined = Stream.of("A", "B")
                .map(Function.identity())
                .collect(Collectors.joining("-"));
        List<String> values = List.of(joined);
        System.out.println(values);
    }
}
~~~

Replace the **four import lines** with one appropriate module import declaration, compile with JDK 25, and predict the output. After replacing with `import module java.base;`, the expected output is:

~~~text
[A-B]
~~~

### Exercise B — Finding an ambiguity error

Given:

~~~java
import module java.base;
import module java.desktop;

class ExerciseB {
    static void main() {
        List<String> values = List.of("one", "two");
        System.out.println(values);
    }
}
~~~

Explain why the compiler can report an error on `List`. Fix the exercise in two ways: single-type import `java.util.List` and fully qualified name `java.util.List` directly in code.

### Exercise C — Proving module import does not replace `requires`

Create a named module `demo.sql` and declare in a source file:

~~~java
import module java.sql;
~~~

Then try compiling when `module-info.java` **does not yet have** `requires java.sql;`, then add `requires java.sql;` and compare. Only fixing the dependency in `module-info.java` lets the module read the needed APIs.

### Exercise D — Ordinary vs. compact source file

Convert the code from `BaseImportDemo.java` into a compact source file using `void main()` and remove the `import module java.base;` line. Verify that `Map`, `LocalDate`, and `Stream` still work on JDK 25. Explain why an ordinary source file does not have this same implicit module import.

### Self-check questions

1. Why can `import module java.base;` replace multiple package imports?
2. What is the difference between a **readable module** and a **type imported by short name**?
3. Why does the single-type import `java.util.List` resolve the ambiguity when `java.desktop` is also imported?
4. Why does `java.net.http.HttpClient` not automatically appear from `import module java.base;`?
5. Why is `IO.println(...)` valid whereas bare `println(...)` is not implicitly valid in an ordinary class?
6. In which kind of source file does Java 25 automatically apply `import module java.base;`?

## 13. Checklist and Practical Usage in Real Projects

- [ ] Using JDK 25 for both `java` and `javac`, not just configuring the IDE display name while the compiler is still an older JDK.
- [ ] Mastered the exact syntax `import module M;`; not confusing modules with packages.
- [ ] Used `List`, `Stream`, `Collectors`, `Function`, `LocalDate`, `Path` after a single `import module java.base;`.
- [ ] Understood limits around `public`, top-level types, package exports, and JPMS readability.
- [ ] Know how to resolve ambiguous simple names when importing multiple modules.
- [ ] Know that module import does not replace `requires` and does not automatically import static members.
- [ ] Distinguish default `java.lang` import from implicit `java.base` import in compact source files.
- [ ] Can explain why large project code styles still sometimes choose explicit single-type imports.

**Recommendation:** module import is very useful for short Java 25 programs, lessons, prototypes, and files that frequently use multiple packages from the same module. For codebases with many libraries, prioritize clarity and team conventions; use single-type imports where names easily collide so reviewers immediately know where types come from.

You do not need to convert source files to module import to leverage other Java 25 capabilities such as **ScopedValue**, **flexible constructor bodies**, **key derivation APIs**, **AOT cache**, or **JFR**. These are independent topics, and import style choice does not determine whether you can use them.

## 14. Official References (Java 25)

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): design goals and standardized status in JDK 25.
- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): examples replacing multiple package imports with `import module java.base;` and resolving name conflicts.
- [Java SE 25 JLS §7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): syntax rules, module readability, imported types, and scope.
- [Java SE 25 JLS §7.3 — Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): compact source files automatically importing types from `java.base`.
- [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): using implicit module import in compact source files.
- [Oracle JDK 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms JEP 511 as an official feature in Java 25.

> **Remember:** `import module java.base;` enables using **short names** for `public` types from packages exported by `java.base`. It **does not** replace JPMS `requires`, does not import static methods, and does not resolve all name collisions. With Java 25, this syntax is official, not preview.
