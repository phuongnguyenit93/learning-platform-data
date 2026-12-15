# Impact of `requires transitive` on Importable Types

## Lesson Objectives

In Java 25, **Module Import Declarations** became an official feature under **JEP 511**. The syntax `import module M;` lets you use short names of many public types in packages exported by module `M`, instead of declaring multiple `import some.package.Type;` statements. More importantly, **the scope of imported types also depends on `requires transitive` in module descriptors**.

The lesson **Impact of `requires transitive` on Importable Types** belongs to the **Module import** chapter of the **JAVA_VERSION_JAVA25** learning module. The goal is to accurately understand the interaction between the JPMS *module graph*, exported packages, and how the compiler brings type names into scope in a source file.

After this lesson, learners can:

1. Distinguish `requires`, `requires transitive`, `exports`, `exports ... to ...`, and `import module`.
2. Determine the set of types importable through a module, including multi-level `requires transitive` relationships.
3. Explain why a module depended upon via plain `requires` does **not** automatically contribute its types to a parent module's `import module`.
4. Build a JPMS example comprising API, model, implementation, and application modules, then change `requires transitive` to observe the difference.
5. Handle readability errors, qualified exports, colliding type names, and the distinction between name imports and access permissions.
6. Apply these rules when designing public APIs, evaluating module descriptor changes, and upgrading to JDK 25.

> **Version baseline:** JEP 511 is standardized in **Java SE 25**; `--enable-preview` is not needed when compiling with JDK 25. Do not use syntax patterns from older preview builds as a basis for production code. This document assumes JDK 25 and a project using the Java Platform Module System (**JPMS**); libraries placed on the classpath/unnamed module are explained separately at the end of the lesson.

## 1. Four Commonly Confused Concepts

In JPMS, two questions must be separated:

- **Which APIs is a module permitted to see?** Answered by **readability** (`requires`) combined with the target module's **exports**.
- **In a source file, which type names can be written shortly without a package prefix?** Answered by **import declarations**, including `import module M;`.

| Syntax | Where placed? | Effect |
|---|---|---|
| `requires M;` | `module-info.java` | Current module reads module `M`; does not automatically propagate readability of `M` to consumers |
| `requires transitive M;` | `module-info.java` | Reads `M` and propagates readability to modules reading the current module |
| `exports p;` | `module-info.java` | Allows other modules to access `public` types in package `p`, provided they read the module |
| `exports p to X;` | `module-info.java` | Exports package `p` only to the named target module, such as `X` |
| `import module M;` | `*.java` source file | Imports *on demand* `public` types in packages appropriately exported by `M` and modules reached via `requires transitive` |

`import module M;` is **not** the same as `requires M;`. The import statement **does not alter the module graph**, creates no new readability edges, does not export packages, and does not open reflective access. It makes type names usable in simple form within the **compilation unit** containing that exact import statement.

## 2. The Official Java 25 Rule

Under **JLS Java SE 25 §7.5.5 — Single-Module-Import Declarations**, the syntax is:

~~~java
import module M;
~~~

For a source file belonging to the current module `C`, this declaration imports on demand (*on demand*) the **`public` top-level classes and interfaces** belonging to:

1. Packages that `M` **exports to `C`**.
2. Packages exported to `C` by modules that `C` reads **by virtue of reading `M`**, namely through the applicable `requires transitive` dependency chain.

Public top-level enum, record, and annotation interface types also fall under the corresponding Java class/interface categories. This import does not turn nested member types or static methods into directly imported names; use standard Java syntax when needed.

**Prerequisite:** `C` must **read `M`**. If the module containing the source file does not read the module named in `import module M;`, the compiler reports an error. Writing an import statement is not a way to bypass declaring `requires`.

The rule can be described algorithmically:

1. Confirm target module `M` exists, is resolved, and is read by the current module.
2. Collect the packages that `M` exports to the current module.
3. Traverse modules indirectly read along **`requires transitive`** edges starting from `M` and subsequent modules along the path.
4. Collect packages exported to the current module from those modules.
5. Take only **`public` top-level types** in eligible packages, then apply Java's scope, shadowing, and ambiguity rules.

**Mental formula:** `import module M` is the set of *exported public types* along the path `M → requires transitive → ...`, **not** “every class on the runtime classpath,” “every module `M` uses,” or “every Maven/Gradle dependency of `M`.”

## 3. Reading a `requires transitive` Diagram

Suppose module `M0` runs an application, `M1` publishes an API, `M4` provides models, and `M5` is an implementation dependency of the API.

~~~mermaid
flowchart LR
    M0["M0 — consumer"] -->|"requires M1"| M1["M1 — API"]
    M1 -->|"requires transitive M4"| M4["M4 — model"]
    M1 -->|"requires M5"| M5["M5 — implementation"]
~~~

The module descriptors (omitting detailed package names):

~~~java
// M0/module-info.java
module M0 {
    requires M1;
}
~~~

~~~java
// M1/module-info.java
module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;
    requires transitive M4;
    requires M5;
}
~~~

~~~java
// M4/module-info.java
module M4 {
    exports p10;
}
~~~

~~~java
// M5/module-info.java
module M5 {
    exports p11;
}
~~~

In a file belonging to `M0`:

~~~java
package app;
import module M1;

class Demo {
    // Simple type names are evaluated here.
}
~~~

Packages contributed by **a single** `import module M1;`:

| Package | Imported on demand? | Reason |
|---|---|---|
| `p1` of M1 | **Yes** | M1 exports it publicly |
| `p2` of M1 | **Yes** | M1 exports it specifically to M0 |
| `p3` of M1 | **No** | M1 exports it only to M3, not M0 |
| `p10` of M4 | **Yes** | M1 has `requires transitive M4` and M4 exports `p10` |
| `p11` of M5 | **No** | M1 has only a regular `requires M5` |

This matches the exact pattern in JLS §7.5.5: *M0 does not automatically import p11 merely because M1 uses M5 internally*. Public type names in `p11` also do not appear automatically via `import module M1`.

### 3.1. Consequences for readability

With `M0 requires M1` and `M1 requires transitive M4`:

- M0 reads M1.
- M1 reads M4.
- M0 **also reads M4** due to the transitive relationship declared by M1.
- M0 can use `public` types of packages exported by M4 to M0; `import module M1` avoids writing numerous explicit type import statements.

Conversely, `M1 requires M5` causes **M1 to read M5**, yet does **not** automatically make M0 read M5. If M0 needs to use types in M5, dependencies and imports must be redesigned accordingly; you cannot ask `import module M1` to cross that boundary automatically.

### 3.2. `requires transitive` paths can span multiple levels

Suppose additionally:

~~~java
module M4 {
    requires transitive M6;
    exports p10;
}
~~~

~~~java
module M6 {
    exports p20;
}
~~~

Then reading M1 causes M0 to read M4 and then M6, and `import module M1;` also adds `public` types in `p20` to the import candidate set, provided the package is exported appropriately.

Do not misread the rule as “traverse at most one extra edge.” It relies on **module readability produced by transitive dependencies** and can propagate across multiple levels. If any edge along the path changes to a regular `requires`, transitive expansion stops there.

## 4. Four-Module Hands-On Project

We will build a minimal Java 25 program with four modules:

| Module | Role | Relationships |
|---|---|---|
| `demo.model` | Provides public data type `Receipt` | Exports package `demo.model` |
| `demo.impl` | Supports internal processing `Formatter` | Exports package `demo.impl` for API use |
| `demo.api` | Publishes `ReceiptService` returning `Receipt` | `requires transitive demo.model`; `requires demo.impl` |
| `demo.app` | Consumer running the program | **Only** `requires demo.api` |

Source files:

~~~text
src/
├── demo.model/
│   ├── module-info.java
│   └── demo/model/Receipt.java
├── demo.impl/
│   ├── module-info.java
│   └── demo/impl/Formatter.java
├── demo.api/
│   ├── module-info.java
│   └── demo/api/ReceiptService.java
└── demo.app/
    ├── module-info.java
    └── demo/app/Main.java
~~~

### 4.1. Model module

File `src/demo.model/module-info.java`:

~~~java
module demo.model {
    exports demo.model;
}
~~~

File `src/demo.model/demo/model/Receipt.java`:

~~~java
package demo.model;

public record Receipt(String code) {}
~~~

`Receipt` is a `public` top-level record in a publicly exported package; therefore it can be used by another module if that module reads `demo.model`.

### 4.2. Implementation module

File `src/demo.impl/module-info.java`:

~~~java
module demo.impl {
    exports demo.impl;
}
~~~

File `src/demo.impl/demo/impl/Formatter.java`:

~~~java
package demo.impl;

public final class Formatter {
    private Formatter() {}

    public static String normalize(String input) {
        return input.trim().toUpperCase();
    }
}
~~~

Here `demo.impl` exports its package so `demo.api` can use `Formatter`. However, **public export alone is not enough** for `demo.app` to access it if `demo.app` does not read this module. In practice, a library might structure implementation differently so export is unnecessary; this example is intentionally simple to clarify the difference between **exports** and **readability**.

### 4.3. API module — the decisive part

File `src/demo.api/module-info.java`:

~~~java
module demo.api {
    requires transitive demo.model;
    requires demo.impl;

    exports demo.api;
}
~~~

File `src/demo.api/demo/api/ReceiptService.java`:

~~~java
package demo.api;

import demo.model.Receipt;
import demo.impl.Formatter;

public final class ReceiptService {
    private ReceiptService() {}

    public static Receipt issue(String rawCode) {
        return new Receipt(Formatter.normalize(rawCode));
    }
}
~~~

The public contract `ReceiptService.issue(...)` returns `Receipt`, meaning it **exposes a type from `demo.model` in its API**. `requires transitive demo.model` gives consumers the ability to read the model through the API module. By contrast, `Formatter` only serves the implementation, so a plain `requires demo.impl` is the right choice.

### 4.4. App module — only requires the API

File `src/demo.app/module-info.java`:

~~~java
module demo.app {
    requires demo.api;
}
~~~

File `src/demo.app/demo/app/Main.java`:

~~~java
package demo.app;

import module demo.api;

public class Main {
    public static void main(String[] args) {
        Receipt receipt = ReceiptService.issue(" r-001 ");

        System.out.println(receipt.code()); // R-001
    }
}
~~~

In `Main.java` there is **no**:

~~~java
import demo.api.ReceiptService;
import demo.model.Receipt;
~~~

Both `ReceiptService` and `Receipt` can be used by short name from `import module demo.api;`, but for **two different reasons**:

- `ReceiptService` belongs to package `demo.api`, which the imported module directly exports.
- `Receipt` belongs to package `demo.model`, read thanks to `demo.api requires transitive demo.model`, and publicly exported by model.

Meanwhile, `Formatter` is not imported by `import module demo.api;`, because the edge to `demo.impl` is only a regular `requires`. Nor does `demo.app` read `demo.impl`.

### 4.5. Compiling and running with JDK 25

In the directory containing `src/`, `java` and `javac` must both belong to JDK 25:

~~~bash
java -version
javac -version
~~~

Use JPMS module source path to compile all modules (create the output directory beforehand if required by the environment):

~~~bash
javac --module-source-path src \
      -d out \
      -m demo.model,demo.impl,demo.api,demo.app
~~~

Then run:

~~~bash
java --module-path out -m demo.app/demo.app.Main
~~~

Expected output:

~~~text
R-001
~~~

The commands above are **hands-on instructions to run in the sample project**, not executed output captured in the document. When using PowerShell, write `javac --module-source-path src -d out -m demo.model,demo.impl,demo.api,demo.app` on one line; Bash-style line-continuation characters are incompatible with PowerShell.

## 5. Experiment A: Removing `transitive` from the API Module

Change only the descriptor of `demo.api`:

~~~java
module demo.api {
    requires demo.model; // REMOVED transitive
    requires demo.impl;

    exports demo.api;
}
~~~

Keep `demo.app` unchanged:

~~~java
module demo.app {
    requires demo.api;
}
~~~

And keep `Main.java` with `import module demo.api;`.

**Expected outcome:** `Receipt` is no longer part of the types imported through `demo.api`; at the same time, `demo.app` no longer reads `demo.model` via the API module. Code using `Receipt` in the consumer may fail to compile because the type in the model module cannot be read or its name cannot be resolved.

The lesson here is not just changing one import statement. For an API with a public method returning `Receipt`, removing `requires transitive demo.model` can **break consumer compilation** even though source code in `ReceiptService` did not change. Module dependencies are part of a library's contract.

**A direct way to recover:** have `demo.app` declare:

~~~java
module demo.app {
    requires demo.api;
    requires demo.model;
}
~~~

Then add an explicit model import:

~~~java
import module demo.api;
import module demo.model;
~~~

Or:

~~~java
import module demo.api;
import demo.model.Receipt;
~~~

Then the consumer declares its dependency on `demo.model` itself, no longer relying on `demo.api`'s transitivity. This is a valid choice if the application **intentionally** uses the model directly; however, it makes consumer coupling more explicit and shows why initial public API design must evaluate `requires transitive`.

**Incorrect:** merely adding `import module demo.model;` while forgetting readability in `module-info.java` when the model is not read. Under the JLS, module import does not grant module read access.

## 6. Experiment B: Can Implementation Be Imported Through the API?

Keep the API version with `requires transitive demo.model` and `requires demo.impl`. In `Main.java`, try:

~~~java
package demo.app;
import module demo.api;

public class Main {
    public static void main(String[] args) {
        Formatter.normalize(" r-001 "); // DOES NOT COMPILE
    }
}
~~~

Even though `demo.api` calls `Formatter` successfully, `Formatter` does not become an imported type through `import module demo.api;`, because `demo.api` only has a plain `requires demo.impl`.

To have the app use `Formatter` directly, the app must read `demo.impl` and import it separately:

~~~java
// module demo.app
module demo.app {
    requires demo.api;
    requires demo.impl;
}
~~~

~~~java
package demo.app;
import module demo.api;
import demo.impl.Formatter;

public class Main {
    public static void main(String[] args) {
        System.out.println(Formatter.normalize(" r-001 "));
    }
}
~~~

Although this compiles, it is usually **not the desired architecture** when `demo.impl` is merely an internal detail. Instead of letting every consumer use the implementation, let the public API provide the needed operations and restrict package exports according to module design policy.

## 7. Qualified Exports: Readability Alone Does Not Guarantee Import

The transitive path only determines module readability. **Export visibility** remains the second gate. You must check whether a package is exported **to the current consuming module**.

Example (an illustrative variation, not the full project from Section 4):

~~~java
module library.api {
    requires transitive library.model;

    exports library.api;
    exports library.friend to consumer.app;
    exports library.operator to admin.tool;
}
~~~

~~~java
module library.model {
    exports library.model;
    exports library.model.internal to admin.tool;
}
~~~

When `consumer.app` reads `library.api` and writes `import module library.api;`:

| Package | Imported into `consumer.app`? | Explanation |
|---|---|---|
| `library.api` | Yes | Unqualified export |
| `library.friend` | Yes | Qualified export to `consumer.app` |
| `library.operator` | No | Exported only to `admin.tool` |
| `library.model` | Yes | Model read via transitivity, model exports publicly |
| `library.model.internal` | No | Exported only to `admin.tool` |

The `import module` statement does not make `library.operator` or `library.model.internal` public to `consumer.app`. Nor can `import library.model.internal.*;` bypass export restrictions if the current module is not permitted access.

### 7.1. `exports` vs. `opens`

`exports` controls ordinary compile-time and link-time access to public types across modules. `opens` serves reflective access under JPMS rules; it is **not** a substitute for `exports` to let `import module` bring types in by short name.

Do not “fix” import errors by opening entire modules, moving libraries into the unnamed module, or indiscriminately using `--add-opens`. Fix **readability** and **exports** properly, or keep internal APIs hidden as designed.

## 8. Comparing `requires transitive` and `import module`

The two tools complement each other yet act at different layers.

| Aspect | `requires transitive` | `import module` |
|---|---|---|
| Location | `module-info.java` | One `*.java` compilation unit |
| Primary effect | Module readability graph | Type names usable without package prefix |
| Scope | Declaring module and modules reading it | Only the source file containing the import |
| Changes runtime module graph? | Yes, it is a module dependency | No |
| Lets downstream read dependency? | Yes | No |
| Automatically exposes packages? | No; still requires `exports` | No |
| Affects public API compatibility? | Potentially very large | Primarily source-file ergonomics |
| Preview feature in Java 25? | No, JPMS has been stable since earlier releases | No; JEP 511 is official in Java 25 |

For instance, the same app could avoid `import module demo.api;` and still declare:

~~~java
import demo.api.ReceiptService;
import demo.model.Receipt;
~~~

It still needs **`module demo.app { requires demo.api; }`** and `demo.api requires transitive demo.model` to read the model when not declaring the model directly. `import module` only reduces import lines; `requires transitive` is what makes the API-to-model path readable by the consumer.

## 9. Standard JDK Example: `import module java.sql;`

In Java 25, the JDK module `java.sql` exposes the JDBC API and has `requires transitive` dependencies on other modules, including `java.logging` and `java.xml`. Consequently, `import module java.sql;` can bring many public types from packages exported by those modules into short-name scope. Simple program example:

~~~java
// JdbcImports.java
import module java.sql;

public class JdbcImports {
    public static void main(String[] args) {
        // DriverManager belongs to java.sql
        DriverManager.getDrivers().asIterator()
                .forEachRemaining(d -> System.out.println(d.getClass()));

        // Logger belongs to java.util.logging, read via java.sql
        Logger logger = Logger.getLogger("demo");
        logger.info("JDBC module import works");

        // XPath belongs to javax.xml.xpath, from java.xml
        XPath xpath = XPathFactory.newInstance().newXPath();
        System.out.println(xpath);
    }
}
~~~

Notice: `XPath` and `XPathFactory` from `java.xml` appear via this import only because `java.sql` transitively requires `java.xml`, and their packages are exported appropriately. `DriverManager.getDrivers()` also uses standard Java APIs. The program does not need a database connection; the list of JDBC drivers may be empty if no driver is on the module path/classpath.

Run in source-file mode with JDK 25:

~~~bash
java JdbcImports.java
~~~

If you want to verify exact dependencies of the active JDK:

~~~bash
java --describe-module java.sql
java --describe-module java.xml
java --describe-module java.logging
~~~

These commands **inspect standard module descriptors**; do not guess the module graph from JAR filenames or package presence on disk.

### 9.1. `java.se` and `java.base`

Java 25 also permits `import module java.se;`. Module `java.se` is primarily an aggregator module that exports no packages of its own, yet **`requires transitive`** many standard modules; thus it can import public types from modules read through it.

When using source-file mode in the unnamed module, `java.se` is not necessarily a default root to resolve. Oracle documentation additionally illustrates:

~~~bash
java --add-modules java.se SomeProgram.java
~~~

Do not assume `import module java.se;` automatically pulls unresolved modules into the graph. Always treat **module resolution/readability** as a prerequisite for import.

In **compact source files**, finalized by **JEP 512** in Java 25, an effect equivalent to `import module java.base;` is already built in. That does not turn an ordinary source file into a compact source file or make every module auto-imported; explicit `import module java.base;` remains useful when writing ordinary source files.

## 10. Colliding Type Names and Import Precedence

Module import is **on-demand**. If two modules export types with the same simple name, the compiler can resolve the right name only when context and import/shadowing rules disambiguate it.

Example:

~~~java
import module java.base;
import module java.desktop;

class Demo {
    List<String> names; // Potentially ambiguous:
                        // java.util.List and java.awt.List
}
~~~

In Java 25, `java.base` also contains `java.lang.classfile.Label`, while `java.desktop` has `java.awt.Label`. Importing both modules can make `Label` ambiguous when used in simple form.

A clean fix is an **explicit single-type import**:

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

class Demo {
    List<String> names = List.of("A", "B");
}
~~~

Or use the fully qualified name:

~~~java
class Demo {
    java.util.List<String> names = java.util.List.of("A", "B");
    java.awt.List awtList = new java.awt.List();
}
~~~

Importing a specific type resolves name collisions across multiple module-on-demand imports. Importing does not merge same-named types into one type; always distinguish the actual package/type.

**Maintainability principle:** module import makes code shorter when using many types from one API module, but in public files or where multiple modules export matching names, **explicit type imports** are often clearer and safer against library changes.

## 11. Boundaries of JPMS and Build Tools

### 11.1. Not every Maven/Gradle dependency is `requires transitive`

Build tools resolve dependency artifacts to build the compile/runtime classpath or module path. They **do not automatically dictate** all JPMS relationships:

- `implementation` in Gradle is not automatically equivalent to `requires` in `module-info.java`.
- A Maven transitive dependency does not mean a Java module also `requires transitive` that module.
- The module graph relies on **actually resolved descriptors**, including automatic/unnamed modules under their specific rules.
- For `import module M;` to work in a **named module**, the current module must read `M`.

When a project gradually migrates from the classpath to the module path, verify module names, `module-info.java`, `requires`, `exports`, and whether libraries resolve as named/automatic modules. Do not use an “IDE auto-completed import” result to conclude JPMS access is valid.

### 11.2. Java 25 still supports ordinary source files

JEP 511 does not force replacing all `import package.Type;` lines with `import module M;`. They can be mixed:

~~~java
package demo.app;

import module demo.api;
import java.time.Instant;
import java.util.List;

class Example {
    List<Instant> timestamps;
}
~~~

Not every module is suitable for broad importing. With large APIs, `import module` can increase name collisions when transitive dependencies or exports change in future releases. Apply it only where clarity and conciseness balance the risk.

## 12. Compatibility When Changing `requires transitive`

Suppose `library.api` currently has:

~~~java
module library.api {
    requires transitive library.model;
    exports library.api;
}
~~~

If changed to `requires library.model;`, **earlier consuming modules may lose readability** to the model, and `import module library.api;` also stops importing model types. The consequence can appear upon recompilation, and in some cases can also affect already-built binaries that relied on the prior readability.

JLS Java SE 25 §13.3 notes that **removing `requires` or removing the `transitive` modifier** can break binary compatibility for programs depending on that module readability relationship. Conversely, adding `requires` or `requires transitive` usually does not directly break binary compatibility in that way, though it may expose module/package conflicts during resolution.

A review checklist for changing `module-info.java` should ask:

1. Does the public API return or accept types from the dependency module?
2. Are consumers currently reading that type through `requires transitive`?
3. Do consumer source files use `import module api.module;`?
4. Is the model's export public or qualified? Does a qualified export include all required consumers?
5. After editing the descriptor, have consumer modules been rebuilt **from source** and has the runtime module graph been verified?
6. Have any new simple-name collisions appeared due to expanding the imported types set?

**Do not convert every `requires` into `requires transitive`** just to reduce import errors. The `transitive` modifier should express an intentional **public API dependency**. If a dependency serves implementation only, plain `requires` is usually right, limiting coupling and keeping the API surface clear.

## 13. Hands-On Test Matrix

Using the project from Section 4, run the following cases on JDK 25:

| ID | Action | Expected |
|---|---|---|
| T1 | API `requires transitive demo.model`, app `requires demo.api` | `import module demo.api` imports `ReceiptService` and `Receipt` |
| T2 | API changes `requires transitive demo.model` to `requires demo.model` | Consumer no longer reads model automatically; code using `Receipt` fails without a direct dependency |
| T3 | App adds `requires demo.model` and explicit import `Receipt` | Compiles if model exports properly |
| T4 | App adds only `import module demo.model` without reading model | Compile-time error because module is not read |
| T5 | App tries to use `Formatter` with only `import module demo.api` | Simple name `Formatter` is unavailable from API import |
| T6 | App `requires demo.impl` and explicitly imports `Formatter` | Type accessible if package is publicly exported |
| T7 | API uses `exports p to admin.tool`, app is not `admin.tool` | App cannot import public types in package `p` |
| T8 | Add multi-level `requires transitive` | Public types from valid exports at the end of the chain appear |
| T9 | Import `java.base` and `java.desktop` both using `List` | Ambiguous; fix with explicit single-type import |
| T10 | Try `import module M` with unresolved/unread module | Compiler reports error; fix graph instead of repeating imports |
| T11 | Import a module across two different source files | Import applies only within the compilation unit containing it |
| T12 | Run app with `java --module-path out -m demo.app/demo.app.Main` | Verifies runtime module resolution and output `R-001` |

Record **commands run, `javac` version, compiler diagnostics, and before/after descriptors**. Do not rely solely on IDE screenshots: module readability errors may prompt IDE quick-fixes that differ from the intended JPMS design.

## 14. Common Misconceptions

| Misconception | Java 25 Reality |
|---|---|
| “`import module M` automatically `requires M`” | No; the current module must read M first |
| “`requires transitive` is an import” | No; it extends readability to downstream modules |
| “Every dependency that M `requires` is imported via M” | No; module import only expands along `requires transitive` paths |
| “`public` is enough; package exports don't matter” | False; requires `public` + matching export + readability |
| “`exports p to X` means anyone can import p” | False; only the named modules have access |
| “`opens` is equivalent to `exports` for the compiler” | False; `opens` serves reflective access |
| “Maven transitive dependency = JPMS `requires transitive`” | False; these are two distinct dependency systems |
| “Broad importing carries no risk” | False; simple-name ambiguity can arise |
| “Module imports are still preview in Java 25” | False; JEP 511 is official, `--enable-preview` not needed |
| “Compact source files need manual `import module java.base`” | No; Java 25 already implicitly imports `java.base` for compact files |

## 15. Self-Practice Exercises

**Exercise A — Reading a module graph.** Given `A requires B`, `B requires transitive C`, `C requires transitive D`, `B requires E`. A has `import module B`. List which packages are imported if B, C, D, and E each export one public package and all exports are unqualified. Explain why E's package is not in the result.

**Exercise B — API design.** You write module `orders.api` with a public method returning `orders.model.OrderSummary`, while using `orders.jdbc` in its implementation. Choose `requires` or `requires transitive` for each dependency and explain the impact on a consumer having `import module orders.api`.

**Exercise C — Qualified exports.** Add a package `orders.internal` exported only to `orders.admin`. Determine why `orders.consumer` cannot import types from that package even with a transitive module read path. Propose an appropriate public API alternative instead of using `--add-exports` to bypass architecture.

**Exercise D — Breaking change.** A library changes `requires transitive model` to `requires model` in a version upgrade. Design a CI test compiling a consumer module to detect that change and state the prerequisites before accepting the migration.

## 16. Checklist for Adoption in a Modern Codebase

Before using module import in Java 25:

- **JDK:** Confirm `javac -version` is 25+; JEP 511 is final, do not use preview flags.
- **Module graph:** Read `module-info.java` and verify that the module being imported can be read.
- **Transitivity:** For types coming through another module, verify the proper `requires transitive` path exists.
- **Exports:** Expect only public types in publicly exported packages or packages qualifiedly exported to the consumer.
- **API design:** Use `requires transitive` only when downstream needs to read the dependency exposed by the public API.
- **Readability vs. import:** Do not replace `requires` with an `import module` line in a file.
- **Ambiguity:** When type names collide, use explicit single-type imports or fully qualified names.
- **Compatibility:** Test both consumer sources and runtime when changing `transitive` in a module descriptor.
- **Toolchain:** Verify Maven/Gradle places modules on the appropriate module path and do not equate transitive artifact dependencies with JPMS dependencies.
- **Maintenance:** Prioritize clarity of module boundaries and public APIs over saving a few import lines.

## Official References

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): official feature in Java 25 and design motivation.
- [Oracle Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): usage, `java.sql` example, ambiguity, and `java.se`.
- [JLS Java SE 25 §7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): import scope by exports and `requires transitive`.
- [JLS Java SE 25 §7.7.1 — Dependences](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7.1): `requires`, `requires transitive`, and module readability.
- [JLS Java SE 25 §13.3 — Evolution of Modules](https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html#jls-13.3): binary compatibility impact of changing module descriptors.
- [Java SE 25 — java.lang.module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): resolution and readability graph computation.
