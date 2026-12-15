# Using Module Import in Unnamed Module and Named Module Code

> **Chapter:** Module import  
> **Learning Module:** `JAVA_VERSION_JAVA25` — leveraging Java 25 capabilities that remain valuable in modern Java development, particularly module imports alongside finalized features such as compact source files, flexible constructor bodies, and `ScopedValue`.  
> **Goal:** Use `import module M;` accurately in **unnamed modules** (classpath apps / small utilities) and **named modules** (projects using the Java Platform Module System — JPMS); understand the boundaries of `requires`, `exports`, module readability, transitive dependencies, and name collisions.
>
> **Currency rule:** `import module` under **JEP 511 is final as of JDK 25** and continues to apply in modern JDKs; this lesson uses only finalized syntax and **does not rely on JDK 23/24 previews**. Reference date: **2026-11-27**.

Just one line:

```java
import module java.base;
```

already allows Java code to use simple names for many public types in packages exported by `java.base`, such as `List`, `Map`, `Stream`, `Path`, and `LocalDate`, instead of writing multiple `import java.util.*;`, `import java.time.*;`, `import java.nio.file.*;` statements. Yet that effect is **compile-time name importing**, not “loading every JAR onto the classpath,” automatically creating dependency edges between Java modules, or bypassing JPMS encapsulation rules.

In particular, the following two statements are **not equivalent**:

- `import module java.sql;`: brings names of **accessible** types from `java.sql` and transitively read modules into the import-on-demand scope of **a single compilation unit**.
- `requires java.sql;`: declares a **module-level dependency** in `module-info.java` so the current module can read `java.sql`.

The lesson starts from that distinction and then practices both ways of organizing code.

## 1. Three Layers: Package, Java Module, and Compilation Unit

Before Java 9, many projects organized classes purely into packages and JARs on the classpath. JPMS allows grouping packages into **named modules**, declaring dependencies, and controlling which packages are exported.

| Concept | Example | What Does It Govern? |
|---|---|---|
| **Package** | `java.util`, `java.sql`, `com.acme.reports` | Namespace for classes/interfaces |
| **Named module** | `java.base`, `java.sql`, `dev.report` | Packages inside the module; dependencies via `requires`; API via `exports` |
| **Unnamed module** | Application code placed on the **classpath** | Has no module name or `module-info.java` file; still obeys visibility limits of other named modules |
| **Compilation unit** | One `.java` file | Where `package` and `import` take effect for types declared in the file |

A class can reside in a **named package** while **still belonging to the unnamed module**. For instance, `com.acme.reports.Main` compiled and run on the classpath without `module-info.java` still lives in the unnamed module. Thus, an **unnamed package** (no `package` line) and the **unnamed module** (no JPMS descriptor) are not the same concept.

```mermaid
flowchart TD
    A[Java source file .java] --> B{Belongs to a JPMS named module?}
    B -- No: classpath --> C[Unnamed module]
    B -- Yes: module-info.java --> D[Named module]
    C --> E[import module M]
    D --> F[module-info.java: requires M]
    F --> G[import module M in source file]
    E --> H[Import accessible public types]
    G --> H
    H --> I{Name collision?}
    I -- Yes --> J[Explicit type import or fully qualified name]
    I -- No --> K[Compile source code]
```

### Import does not replace module resolution

`import module M;` **does not “download or pull in module M.”** Module M must exist and be in the set **resolved/read** by the current compilation unit:

- For a **named module**, `requires M;` or another valid module-read path must provide readability.
- For the **unnamed module**, it can read already-resolved named modules; modules on the module path not yet resolved may need `--add-modules`.
- Even when readable, only public types in **appropriately exported** packages can be imported. Packages only `opens`-ed for reflection do not automatically become compile-time APIs.

## 2. Official JEP 511 Syntax in JDK 25

JEP 511 finalized Module Import Declarations in JDK 25. Syntax:

```java
import module M;
```

Where `M` is a **module name**, such as `java.base`, `java.sql`, `java.xml`, `java.net.http`, or a named module provided by the project. Do not write `import module java.util;` because `java.util` is a **package**, not a module name.

A module import performs an **on-demand import** of:

1. All **`public` top-level classes/interfaces** in packages that module `M` exports to the current module.
2. Public top-level types in packages exported by modules that the current module **reads by virtue of reading M** (typically `M requires transitive T`).

“On demand” means the compiler only looks up simple names when referenced by code, rather than creating fields/methods/instances or loading every class automatically.

### Comparing three import styles

```java
// Approach 1: single-type imports
import java.util.List;
import java.util.Map;
import java.time.LocalDate;
```

```java
// Approach 2: package-on-demand imports
import java.util.*;
import java.time.*;
```

```java
// Approach 3: module-on-demand import
import module java.base;
```

Difference: `java.util.*` affects only public types directly inside **package `java.util`**, without automatically importing `java.util.stream` or `java.time`. `import module java.base;` can cover exported packages belonging to the **same `java.base` module**.

**Not a static import.** `import module java.base;` does not automatically make `max(1, 2)` available directly when the method lives in `Math`. To call `max` without a qualifier, use `import static java.lang.Math.max;` or call `Math.max(...)`.

### Checking the Java version

```bash
java -version
javac -version
```

**JDK 25+** is required for this finalized feature. If code still passes `--enable-preview` just for `import module`, remove that unnecessary flag. JDK 23/24 previously tested module import in preview; do **not** use the JDK 24 setup as the standard for new work.

## 3. Practice A: Ordinary Class in the Unnamed Module

Create a dedicated lab folder, such as `module-import-lab/unnamed`. File `BaseImports.java` has **no `module-info.java`**:

```java
import module java.base;

public class BaseImports {

    public static void main(String[] args) {
        List<String> names = List.of("Java", "Modulith", "JFR");
        Map<String, Integer> lengths = names.stream()
                .collect(Collectors.toMap(
                        Function.identity(),
                        String::length
                ));

        Path path = Path.of("reports", "summary.txt");
        LocalDate date = LocalDate.of(2026, 11, 27);

        System.out.println("date=" + date);
        System.out.println("path=" + path);
        System.out.println("lengths=" + lengths);
    }
}
```

The simple names come from different packages yet share the same `java.base` module:

| Simple Name | Originating Package | Provided via Module |
|---|---|---|
| `List`, `Map` | `java.util` | `java.base` |
| `Collectors` | `java.util.stream` | `java.base` |
| `Function` | `java.util.function` | `java.base` |
| `Path` | `java.nio.file` | `java.base` |
| `LocalDate` | `java.time` | `java.base` |

Run in source-file mode:

```bash
java BaseImports.java
```

Or compile and run separately:

```bash
javac --release 25 BaseImports.java
java BaseImports
```

Do not use `--enable-preview`. Entry ordering in the `Map` produced by the collector is **not guaranteed**; verify only that the three key/length pairs exist, without asserting on printed order.

**Why does this file belong to the unnamed module?** It runs as a program on the classpath/source-file mode and has no `module-info.java` declaring a named module. The file is still an **ordinary compilation unit** because it declares `public class BaseImports`; it is not a compact source file.

### Next example: `java.sql` in the unnamed module

File `SqlQuick.java`:

```java
import module java.sql;

public class SqlQuick {

    public static void main(String[] args) {
        SQLException diagnostic = new SQLException("demo only");
        Logger logger = Logger.getLogger(SqlQuick.class.getName());

        logger.info("JDBC type is available");
        System.out.println(diagnostic.getClass().getSimpleName());
        System.out.println("Logger module: "
                + Logger.class.getModule().getName());
    }
}
```

Run:

```bash
java SqlQuick.java
```

`SQLException` comes from package `java.sql`; `Logger` comes from `java.util.logging` in module `java.logging`. Because `java.sql` has `requires transitive java.logging`, importing `java.sql` includes transitively exposed public types of `java.logging`. JDK 25 also permits importing public types from `java.xml` via `java.sql`'s transitive requirement.

The sample **does not connect to a database** and needs no JDBC driver: it only checks that the compiler can resolve the types. If switching to actual DB access, you still need a driver, connection configuration, secrets, and proper error handling; `import module java.sql;` does not install a driver.

### Can `import module` be used in named-package code on the classpath?

Yes. For example, file `src/com/acme/tool/Job.java`:

```java
package com.acme.tool;
import module java.base;

public class Job {
    public static void main(String[] args) {
        List<String> tasks = List.of("index", "report");
        System.out.println(tasks);
    }
}
```

If compiled on the classpath, the file still belongs to the **unnamed module** despite declaring `package com.acme.tool;`. Named-module membership comes from **JPMS configuration and module descriptors**, not package names.

## 4. Practice B: Using Module Import in a Named Module

A **named module** has `module-info.java` and sits on the module path when built/run under JPMS. In a named module, `import module M;` **does not replace** `requires M;`.

Structure of project `named`:

```text
named/
  src/
    dev.report/
      module-info.java
      com/
        example/
          report/
            ReportApp.java
```

### 4.1. Declaring module-level dependency

`src/dev.report/module-info.java`:

```java
module dev.report {
    requires java.sql;
}
```

`requires java.sql;` establishes the dependency so module `dev.report` **can read** `java.sql`. At the same time, because `java.sql` transitively requires `java.logging` and `java.xml`, `dev.report` reads those modules as well.

**`requires java.base;` is unnecessary:** every named module other than `java.base` reads `java.base` implicitly.

### 4.2. Using the import in a compilation unit

`src/dev.report/com/example/report/ReportApp.java`:

```java
package com.example.report;

import module java.sql;

public class ReportApp {

    public static void main(String[] args) {
        SQLException example = new SQLException("connection unavailable");
        Logger log = Logger.getLogger(ReportApp.class.getName());

        log.info("Report module is running");
        System.out.println("module="
                + ReportApp.class.getModule().getName());
        System.out.println("exception="
                + example.getClass().getSimpleName());
    }
}
```

Expected output includes `module=dev.report` and `exception=SQLException`; the log line may appear on stderr formatted by the logging provider.

### 4.3. Compiling and running on the module path

From inside directory `named`:

```bash
javac --release 25 --module-source-path src -d out -m dev.report
java --module-path out --module dev.report/com.example.report.ReportApp
```

`javac` locates named module `dev.report` under `src`, compiles both the descriptor and source, and writes output to `out`. `java --module-path out --module ...` runs the entry point `ReportApp` in that named module.

This is a **JPMS project**, unlike `java SqlQuick.java` in the unnamed example. There is no `--enable-preview` flag because JEP 511 is final.

With Maven/Gradle, build tools may supply the `module-path` and invoke the compiler differently. Verify that the build is actually **running on the module path**, rather than merely having a `module-info.java` file sitting in the repo.

### 4.4. Intentional failure test: deleting `requires java.sql;`

Change the descriptor to:

```java
module dev.report {
}
```

Keep `import module java.sql;` in `ReportApp.java` and recompile. The compiler must reject it because module `dev.report` **does not read** module `java.sql`. Exact diagnostic wording may vary across compilers/JDKs; the key point is the readability rule.

Restore `requires java.sql;` so the program compiles. Do **not** casually add `--add-reads` just to work around the descriptor; that switch can help during diagnostics/migration, whereas a proper module should state lasting dependencies in `module-info.java`.

## 5. Clearly Separating `import module` and `requires`

| Question | `import module java.sql;` | `requires java.sql;` |
|---|---|---|
| Where written? | Inside a Java compilation unit, e.g. `ReportApp.java` | Inside `module-info.java` |
| Scope | Convenient type names **within the compilation unit** | Readability for the **entire module** |
| Brings `SQLException` into short-name scope? | Yes, if the type is accessible | No; source still needs type imports or full names |
| Makes the current module read `java.sql`? | **No** | **Yes** |
| Grants access to unexported internal packages? | No | No |
| Converts a classpath app into a named module? | No | The descriptor is part of a named module's structure |
| Needed in unnamed module? | Usable to shorten import lists | `requires` is not declared in the unnamed module |
| Needed for `java.base`? | Optional by need; handy in ordinary source | Unnecessary because `java.base` is implicitly read |

The following example **does not** create a module dependency:

```java
// This is an ordinary .java file with an import, not module-info.java
import module java.sql;

public class Example {
    public static void main(String[] args) {
        System.out.println(SQLException.class.getName());
    }
}
```

In the unnamed module, this example can run because `java.sql` is among system modules resolved on the classpath. In a **named module**, a valid descriptor/readability as shown in Section 4 is required.

## 6. How Does `requires transitive` Affect Module Import Scope?

This is useful when designing libraries whose public APIs depend on types from other modules.

Suppose there are three named modules:

```text
dev.client
    └── requires dev.api
            └── requires transitive java.sql
                    ├── requires transitive java.logging
                    └── requires transitive java.xml
```

Descriptor of `dev.api`:

```java
module dev.api {
    requires transitive java.sql;
    exports com.acme.api;
}
```

Descriptor of `dev.client`:

```java
module dev.client {
    requires dev.api;
}
```

In source code belonging to `dev.client`:

```java
package com.acme.client;

import module dev.api;

// Example method inside a class in dev.client:
void inspect(SQLException issue) {
    System.out.println(issue.getSQLState());
}
```

The method snippet above is an **illustrative fragment** placed inside a normal class declaration, not a standalone runnable Java file. Because `dev.api` declares `requires transitive java.sql`, module `dev.client` reads the related modules through `dev.api`, and `import module dev.api;` allows usable public types to appear by short name under JLS rules.

Contrast:

- If `requires transitive java.sql;` is changed to `requires java.sql;` in `dev.api`, module `dev.client` **does not automatically** read `java.sql` just by reading `dev.api`.
- If `dev.client` actually uses the `java.sql` API directly after that change, add `requires java.sql;` to the client's descriptor and import accordingly in source.
- If `dev.api` returns `SQLException`/`Connection` from its **public API**, `requires transitive java.sql;` is a reasonable choice so API consumers also read the required types.
- Do not mark every dependency `transitive` for convenience. Expose only dependencies belonging to the **API contract** to avoid spreading coupling.

### Model of transitively exported types

Not every module required by `M` is imported by `import module M`. Only modules that the compilation unit **reads by virtue of reading M** transitively are considered; `exports` of the type's owning module still applies afterwards. A regular `requires T` dependency in `M` is **not** equivalent to `requires transitive T`.

JLS 25 gives an example where `M1` exports `p1` and `p2 to M0`, and has `requires transitive M4` and `requires M5`. `import module M1` in `M0` imports public types in `p1`, `p2`, and exported packages of `M4`, while **not** importing `p3` (exported only to another module) or packages in `M5` that are not read transitively.

## 7. `exports`, `opens`, and Qualified Exports Still Apply

Suppose module `dev.catalog`:

```java
module dev.catalog {
    exports com.acme.catalog.api;
    exports com.acme.catalog.partner to dev.partner;
    opens com.acme.catalog.internal to dev.framework;
}
```

When `dev.consumer` reads `dev.catalog` and uses:

```java
import module dev.catalog;
```

it can reference by short name only **`public` top-level types** in packages exported to `dev.consumer`, such as `com.acme.catalog.api`.

- `com.acme.catalog.partner` is exported only to `dev.partner`, so it is **not** public API for `dev.consumer`.
- `com.acme.catalog.internal` is only `opens`-ed to `dev.framework` for appropriate reflection; it does **not** mean `dev.consumer`'s compiler can use internal classes as public API.
- Package-private types (not `public`) do not become accessible merely because the package is exported or because a module import exists.
- Using reflection to access non-public members has different conditions from `import`. Do not treat `--add-opens` or `--add-exports` as the default solution for module design.

**Rule:** module import changes **how type names are written**, not **access permissions**.

## 8. Name Collisions Across Multiple Module Imports

Because `import module M;` brings many names into the same scope, classes with **matching simple names** from different packages can cause compilation errors.

Illustrative example (solely to test name collisions, not recommending AWT for new business UIs):

```java
import module java.base;
import module java.desktop;

public class AmbiguousExample {
    public static void main(String[] args) {
        List<String> names = List.of("one", "two");
        System.out.println(names.size());
    }
}
```

The compiler may report `List` as **ambiguous** because both `java.util.List` (Java Collections) and `java.awt.List` (AWT) are imported by module. Two different classes share the same simple name; even though the code wants `java.util.List`'s `of` method, the compiler does not resolve ambiguity based on programmer intent.

### Approach 1: explicitly import the exact type

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedExample {
    public static void main(String[] args) {
        List<String> names = List.of("one", "two");
        System.out.println(names.size());
    }
}
```

`import java.util.List;` is a **single-type import**, so it wins over the two module-imports-on-demand when resolving `List`.

### Approach 2: use the fully qualified name

```java
import module java.base;
import module java.desktop;

public class QualifiedExample {
    public static void main(String[] args) {
        java.util.List<String> names =
                java.util.List.of("one", "two");
        System.out.println(names.size());
    }
}
```

When multiple imports make scope hard to read, prefer writing `import java.util.List;` explicitly or reducing the number of module imports.

### Key resolution rule

In JDK 25, shadowing/precedence rules across import styles let a `single-type import` disambiguate a type imported by module-import-on-demand. `type-import-on-demand` declarations like `import java.util.*;` can also shadow types imported by module import. Even so, in rigorously reviewed code, a **single-type import or fully qualified name** usually states intent more clearly.

Do not blanket an entire project with `import module java.se;` just for brevity: many classes can collide in name (e.g., `List`, `Label`) and make reading, refactoring, or code completion less clear.

## 9. Module `java.se`: Why Might `--add-modules` Be Needed?

`java.se` is an **aggregator module** representing the standard Java SE modules. It **exports no packages of its own**, yet `requires transitive` the relevant modules, including `java.base`. Therefore:

```java
import module java.se;
```

can bring many standard Java API types into import scope, such as `List` (base), `HttpClient` (java.net.http), `Connection` (java.sql), and types exported by other standard modules.

### In the unnamed module

Per Oracle's Java 25 guide, `java.se` **is not in the default root modules set of the unnamed module**. When practicing with `import module java.se;`, add `--add-modules java.se` to resolve the aggregator module.

Example file `SeQuick.java`:

```java
import module java.se;

public class SeQuick {
    public static void main(String[] args) {
        List<String> values = List.of("a", "b");
        System.out.println("count=" + values.size());
        System.out.println("http-module="
                + HttpClient.class.getModule().getName());
    }
}
```

Run:

```bash
java --add-modules java.se SeQuick.java
```

Or:

```bash
javac --release 25 --add-modules java.se SeQuick.java
java --add-modules java.se SeQuick
```

`HttpClient` comes from `java.net.http`; module import does not start an HTTP client or make a network request. The example only queries type and module metadata.

**For a named module**, instead of relying on `--add-modules` at deployment, if you genuinely choose the `java.se` aggregator, the descriptor must declare `requires java.se;` or establish appropriate readability. However, **avoid defaulting to `requires java.se` for every project**, as the dependency is overly broad; it is usually better to declare `requires java.sql;` or `requires java.net.http;` matching the APIs actually used.

## 10. Do Compact Source Files Need `import module java.base`?

In JDK 25, a compact source file under **JEP 512 (final)** automatically has an effect equivalent to:

```java
import module java.base;
```

Example file `CompactDemo.java` (no explicit `class`):

```java
void main() {
    List<String> labels = List.of("Java25", "JPMS");
    Map<String, Integer> sizes = labels.stream()
            .collect(Collectors.toMap(
                    Function.identity(),
                    String::length
            ));

    IO.println(sizes);
}
```

Run:

```bash
java CompactDemo.java
```

There is no need to write `import module java.base;` because JEP 512 automatically provides this import for **compact compilation units**; `IO.println` is Java 25's finalized `java.lang.IO` API and requires the `IO.` qualifier under official syntax.

However, an **ordinary Java class** in the unnamed module does **not automatically** receive module import for all of `java.base` (it only gets the traditional implicit `java.lang.*` import). That is why in `BaseImports.java` in Section 3 we wrote `import module java.base;` explicitly.

**Note:** compact source files often go with the unnamed package and unnamed module for small programs; that does not mean `import module` only works in compact source files. Module import also works in **ordinary classes of named modules**, as shown in Section 4.

## 11. Special Cases in Named Modules

### 11.1. `import module` is also valid in `module-info.java`

Per Java Language Specification §7.5.5, module imports may appear before a module declaration to use **simple type names in the descriptor**, such as service names in `uses` or `provides`.

**Illustrative structural fragment**, assuming a valid JDBC driver implementation exists:

```java
import module java.sql;

module dev.jdbc.provider {
    requires java.sql;
    provides Driver with com.acme.jdbc.CustomDriver;
}
```

Here `Driver` can be understood as `java.sql.Driver` via import-on-demand; `com.acme.jdbc.CustomDriver` must genuinely implement the driver contract, reside inside the module, and satisfy valid JPMS constraints. This snippet is **not a complete JDBC driver project** and does not recommend writing custom drivers just to learn the syntax.

An import at the top of `module-info.java` still **does not replace** `requires java.sql;`.

### 11.2. Exported packages and readable modules always go together

For `dev.report` code to use `Connection` from `java.sql`, all of the following must hold simultaneously:

1. `dev.report` **reads** `java.sql` — via `requires java.sql;` or a valid transitive path.
2. `java.sql` **exports package `java.sql`** to the calling module.
3. `Connection` is a `public` type.
4. `ReportApp.java` imports it via `import module java.sql;`, `import java.sql.Connection;`, or uses its fully qualified name.

The fourth condition concerns only **source naming rules**; it does not replace the first three conditions.

### 11.3. When a module wants to export an API containing types from another module

If a public API of `dev.api` contains `java.sql.Connection` in its signature, `requires transitive java.sql;` allows clients to read those types through `dev.api`. This is a **module API design** decision, not a requirement imposed by `import module`. Do not overuse `transitive` for implementation-only dependencies.

## 12. Testing and Diagnostic Workflow

Minimal tests to run in JDK 25:

| Case | Sample Change | Expected Outcome |
|---|---|---|
| Unnamed module, `java.base` | `java BaseImports.java` | Compiles + runs; `List`/`Path`/`LocalDate` resolve |
| Unnamed module, `java.sql` | `java SqlQuick.java` | `SQLException` and `Logger` recognized |
| Named module with `requires java.sql` | `javac ... -m dev.report` then `java -m dev.report/...` | Compiles + runs, module name = `dev.report` |
| Named module missing `requires java.sql` | Delete `requires` line while keeping `import module java.sql;` | Compile error on readability |
| Ambiguous module import | Two imports `java.base` and `java.desktop`, short `List` call | Compile error on ambiguity |
| Fixing ambiguity | Add `import java.util.List;` | Compiles + runs |
| Unresolved `java.se` in unnamed module | Omit `--add-modules java.se` in `SeQuick` | May fail because `java.se` is not in resolved root graph |
| `java.se` with `--add-modules` | `java --add-modules java.se SeQuick.java` | Compiles + runs |
| Compact source implicit import | `java CompactDemo.java` | No explicit `import module java.base;` needed |

If errors occur, diagnose in order:

1. **JDK version:** do `java -version` and `javac -version` match JDK 25+?
2. **Is the module name right?** `java.base` and `java.sql` are modules; `java.util` is a package—do not place it after `import module`.
3. **Resolved module set?** For `java.se` or a custom module path, check `--module-path`, `--add-modules`, descriptors, and module graph.
4. **Readability:** named module is missing `requires M;` or a valid transitive read path.
5. **Exports:** is the package exported by the target module to the current module?
6. **Simple-name collision:** do two types share the same name from different imports?
7. **Compile/run mode:** is the project actually running on classpath or module path, and is the right `java ...` launcher mode used?

Useful diagnostic commands:

```bash
java --list-modules
java --describe-module java.sql
java --describe-module java.se
jdeps --module-path out --list-deps out/dev.report
```

`jdeps` is a dependency-analysis tool. Appropriate syntax and inputs depend on build structure; the `jdeps` command here illustrates the lab project built under `out`. `java --describe-module java.sql` shows the module's package exports and `requires transitive` entries.

Do not fix issues merely by adding `--add-opens`, `--add-exports`, or `--add-reads` and ignoring the root cause. Those flags fit specific migration scenarios, not good module API/descriptor design in a new project.

## 13. When to Choose Module Import vs. Traditional Imports

**Choose `import module` when:**

- A concise program/demo uses many types from different packages of one module with clearly exported APIs.
- Code aims to teach JPMS and needs to express “types in this module's API” in fewer lines.
- A library's API aligns cohesively with a single module and client code understands module boundaries.
- Each compilation unit is reviewed and readers know which names are imported on demand.

**Choose single-type imports when:**

- Production files need simple, explicit dependencies and minimal name ambiguity.
- Multiple modules export colliding type names.
- Team/IDE/Checkstyle conventions mandate explicit imports.
- You want diffs to show each newly referenced class explicitly.

| Criterion | `import module M;` | `import p.Type;` |
|---|---|---|
| Line count when using many packages | Usually fewer | Can be many |
| Per-type clarity | Lower | Higher |
| Risk of simple-name collision | Can increase | Usually easier to control |
| Changes `module-info.java`? | No | No |
| Increases access permissions? | No | No |
| Valid in unnamed module? | Yes, when module is resolved/read | Yes, when type is accessible |
| Usable in named module? | Yes, readability must still hold | Yes, readability must still hold |

**Long-term adoption advice:** do not automatically convert every `import java...` into `import module java.se;`. Optimize for **code readability and project boundaries** first, and reducing boilerplate second.

## 14. Synthesis Exercise: Three Access Levels

A team has three programs:

- `A` is a classpath tool (unnamed module) needing `List` and `Path`.
- `B` is a named module `dev.report` needing JDBC `SQLException`.
- `C` is a named module `dev.client` using API `dev.api`; `dev.api`'s public API exposes types from `java.sql`.

**Tasks:**

1. Write the import for `A` in exactly **one** line and run with `java File.java`.
2. Write `B`'s `module-info.java` and `ReportApp.java` so `import module java.sql;` is valid.
3. Write `dev.api`'s descriptor so `C` **reads** `java.sql` transitively through `dev.api`.
4. Intentionally make `B` fail by deleting `requires` and explain why module import **cannot rescue it**.
5. Trigger a name collision with two module imports, then fix it with a single-type import.
6. Test `import module java.se;` in the unnamed module with and without `--add-modules java.se`; explain the effect of resolution.
7. State why `opens com.acme.internal` does not allow types there to become ordinary imported APIs.

**Key answers:**

| Case | Essential Components |
|---|---|
| `A` | `import module java.base;`, no JPMS descriptor required |
| `B` | `module dev.report { requires java.sql; }` and `import module java.sql;` in source |
| `C` | `dev.api` uses `requires transitive java.sql;`; `dev.client` uses `requires dev.api;` |
| `List` collision | Add `import java.util.List;` or use `java.util.List` |
| Unnamed `java.se` | Add `--add-modules java.se` to resolve the aggregator per JDK 25 guidance |
| `opens`-only package | Not `exports`; does not grant compiler type access |

**Completion criteria:** learners distinguish **(a) importing type names, (b) module dependency/readability, and (c) package exports**, accurately predict compile errors, and explain how to resolve them without accidentally breaking JPMS encapsulation.

## 15. Academic Pitfalls to Avoid

| False Statement | Accurate Statement |
|---|---|
| “`import module java.sql;` automatically adds a JPMS dependency.” | Import affects a compilation unit; named modules still need readability/`requires`. |
| “Only named modules can use `import module`.” | `import module` works in both **unnamed modules** and **named modules**. |
| “`java.util` is a module name to import.” | `java.util` is a **package**; the corresponding module is `java.base`. |
| “`import module java.base;` lets you reference package-private types.” | Only `public` top-level types in exported packages, under existing access rules. |
| “`opens` and `exports` are the same.” | `opens` serves reflective access; `exports` serves compile-time API access. |
| “`requires` is synonymous with `requires transitive`.” | `transitive` allows clients to read dependencies exposed in public APIs; regular `requires` does not propagate readability that way. |
| “A named package is always a named module.” | Classpath code with a named package still resides in the **unnamed module**. |
| “Just importing `java.se` gives you everything.” | `java.se` must be resolved; imports do not replace runtime/plugin dependencies or access rights. |
| “Module import was preview, so Java 25 must enable preview.” | **JEP 511 is final in 25**; `--enable-preview` is not required. |
| “Module import means importing all static methods.” | It imports public top-level types; it **does not automatically static-import methods/fields**. |
| “To fix compiler errors, just add `--add-exports`.” | Check descriptors/readability/exports first; do not arbitrarily expose internal APIs. |

## 16. Official Sources and Keeping Knowledge Current

1. [Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `import module M;` syntax, `java.base`, `java.sql`, ambiguous imports, and `java.se`.
2. [Java SE 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms **JEP 511 is final**, no longer preview in Java 25.
3. [Java Language Specification 25 — §7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): import rules, readability, transitive exports, qualified exports, usage in unnamed/named modules and `module-info.java`.
4. [JLS 25 — §7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `requires transitive`, `exports`, `opens`, unnamed modules.
5. [Java SE 25 — `java.sql` module summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/module-summary.html): exports and transitive dependencies on `java.logging` and `java.xml`.
6. [Java SE 25 — `java.se` module summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.se/module-summary.html): aggregator module and transitive requirements.
7. [Java SE 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html), [`javac` compiler](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): classpath, module path, `--add-modules`, and source-file mode.
8. [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): design goals and finalization in JDK 25.
9. [Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): verifies module import remains an official capability in modern JDK releases beyond 25.

**Currency principle:** do not take “second preview” information from JDK 24 as the status for Java 25, do not pass preview flags for `import module`, and do not confuse import-on-demand with module read/export permissions. When upgrading projects, verify the actual active JDK, `module-info.java` structure, module resolution, and simple-name collisions using the target JDK's compiler.

**Conclusion:** `import module M;` makes source code shorter in **both unnamed and named modules**. In the unnamed module, ensure `M` is resolved; in a named module, ensure a valid `requires`/readability relationship exists. In both, Java still enforces `exports` and name-resolution rules—which is what makes module import convenient without breaking JPMS encapsulation.
