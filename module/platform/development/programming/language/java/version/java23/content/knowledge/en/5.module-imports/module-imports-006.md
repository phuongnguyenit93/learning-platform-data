# Relationship with `requires` and Module Readability

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Import module.
>
> **Objective:** accurately understand the relationship among `import module M;`, `requires M;`, `requires transitive M;`, `exports`, and `opens`; verify **module readability**, accessibility of public types, and the origins of imported types; and build JPMS examples compilable on JDK 23 (preview) and JDK 25+ (standard).

**Updated November 29, 2026:** `import module` was introduced in **JDK 23/JEP 476 (first preview)**, tested a second time in **JDK 24/JEP 494 (second preview)**, and **standardized in JDK 25/JEP 511**. JDK 26/27 continue supporting this standardized syntax without requiring `--enable-preview` for module imports alone. By contrast, `module-info.java`, `requires`, `requires transitive`, and `exports` have been **standard JPMS mechanisms since JDK 9**, not a Java 23 preview feature. For modern development, prefer a maintained JDK and use standard JDK 25+ semantics; enable preview only when specifically studying JDK 23/24.

**Most important rule:** `requires` establishes **readability** (permission to read a module) in the **module graph**; `exports` determines **whether a package/type is accessible** to the calling module; `import module` merely lets **the names of accessible public types** be used without fully qualified names inside **one source file**. Writing `import module M;` **does not auto-generate `requires M;`, does not add a read edge, and does not make unexported packages public**.

## 1. Real-World Scenario: A Class Is on Disk, Yet the Compiler Reports It Inaccessible

Suppose an application uses `java.sql.Connection` and `java.util.logging.Logger`. A developer accustomed to the classpath might try:

~~~java
import module java.sql;

public final class Demo {
    Connection connection;
    Logger logger;
}
~~~

In Java 23+, this syntax can be valid **provided the language feature is enabled and the module graph satisfies its conditions**. In a **named module**, you must also declare:

~~~java
module com.example.demo {
    requires java.sql;
}
~~~

In particular, `java.sql` declares **`requires transitive java.logging`** and **`requires transitive java.xml`**, so the importer can use exported public types from these transitively read modules. However, if you omit `requires java.sql;` in a named module, **seeing `java.sql` in the JDK image is not enough** to make `import module java.sql;` valid.

You must ask four separate questions:

| Question | Where It Is Decided | Example |
| --- | --- | --- |
| Is the module **resolved**? | JDK runtime image, module path, and root modules | Is `java.sql` in the graph? |
| Does my module **read** it? | `requires`, `requires transitive`, and the module graph | Does `com.example.demo` read `java.sql`? |
| Is the package **exported** to me? | Descriptor of the module providing the type | Does `java.sql` export `java.sql`? |
| Does the type have a **simple name** in the source file? | `import` and name resolution | Can I write `Connection` instead of `java.sql.Connection`? |

**Do not conflate** these layers. A JAR present on `--module-path` may still be **unresolved**; a resolved module may still **not be read by the current module**; a readable module may contain **unexported packages**; and an accessible type still needs an import or full name to be referenced.

## 2. Four Mechanism Layers in JPMS

~~~text
   1. OBSERVABLE / RESOLVED
       Is Module B in the module graph?
                    │
                    ▼
   2. READABILITY
       Module A ──requires──▶ B
       or A reads B via requires transitive
                    │
                    ▼
   3. ACCESSIBILITY
       Does B export package p to A?
       Is type p.T public?
                    │
                    ▼
   4. SOURCE NAME RESOLUTION
       import module B; or import p.T;
       Can T be written instead of p.T in this file?
~~~

### 2.1. `requires M;`: Module-Level Dependency

Placed in `module-info.java`:

~~~java
module com.example.report {
    requires java.sql;
}
~~~

This states that `com.example.report` **reads `java.sql`** once module resolution succeeds. That relationship is at the **module level**, so every source file in the report module shares the same readability to `java.sql`.

However, `requires java.sql;` **does not automatically insert `import java.sql.Connection;`** into each source file. Source files still need imports or fully qualified names.

### 2.2. `import module M;`: Source-File-Level Import Declaration

Placed inside `Main.java`, not inside a `requires` directive:

~~~java
import module java.sql;
~~~

It allows using simple names of **public top-level types** in packages that module `java.sql` exports **to the current module**, as well as public types from modules read **by virtue of transitive relationships when reading `java.sql`**.

This import **applies only to the compilation unit containing it**. A sibling `Worker.java` in the same package still must declare its own imports or use qualified names.

### 2.3. `exports p;`: Which Packages Can Be Accessed?

In the module supplying types:

~~~java
module com.example.library {
    exports com.example.library.api;
}
~~~

Public types in `com.example.library.api` are accessible to other modules **that read `library`**. If `library` has a package `com.example.library.internal` without an `exports` clause, import-on-demand **does not turn those classes into public API**.

### 2.4. `requires transitive M;`: Forwarding Readability to Clients

~~~java
module com.example.library {
    exports com.example.library.api;
    requires transitive java.sql;
}
~~~

If a client module declares `requires com.example.library;`, it **reads `library`** and **reads `java.sql`** via `library`'s `requires transitive`. This is useful when public methods in `library` accept or return `java.sql.Connection` or `SQLException`.

**There is no automatic forwarding** from a plain `library requires java.sql` (non-transitive) to all clients. Reading module B **does not automatically make a module read every plain dependency of B**.

## 3. Exact Rules of Module Import in the JLS

Under **JLS `7.5.5 — Single-Module-Import Declarations** (standard in JDK 25), writing:

~~~java
import module M;
~~~

means:

1. **The current module must read M**; otherwise, it is a **compile-time error**.
2. On-demand import includes **public top-level classes and interfaces** in **packages M exports to the current module**.
3. In addition, it can import types in packages exported by **modules that the current module reads by reading M**—that is, **`requires transitive`** branches from M in the module graph.
4. It does not import **private/package-private types** or packages **not exported** to the current module.
5. It does not automatically import **static fields/methods** like `import static`.
6. It does not import names for an entire package or all source files; its scope is **the compilation unit**.
7. If multiple types with the same simple name are imported on demand, referencing that name can be **ambiguous**; use a single-type import or fully qualified name.

**Distinguish these two conditions right away:** a **readable** module does not guarantee **exported** packages, and an exported package does not guarantee the current module **reads** the module containing that package. Both conditions must hold when accessing types from another module.

### 3.1. A Shorthand View of Transitive Relationships

~~~text
A requires B
B requires transitive C
B requires D

A reads:
   B
   C       (via requires transitive)
A does NOT automatically read:
   D       (merely plain requires of B)

import module B; in A:
   imports accessible public types exported from B
   and from C via transitive readability.
   Does not automatically pull types from D merely because B depends on D.
~~~

Even if A reads D through **some other relationship**, that does not turn `import module B;` into "import every module that A reads". Module import scope depends strictly on relationships through **B itself**.

### 3.2. `java.base` Does Not Imply Every Module Is Implicit

Named modules have an implicit dependence on `java.base` (except `java.base` itself). Ordinary Java source files also implicitly import `java.lang.*`.

That **does not** mean `java.sql`, `java.net.http`, or an application module is implicitly required. You must generally declare explicit `requires` for those modules in the descriptor.

## 4. Main Example: Named Module with `requires java.sql`

The goal is to run **without needing a database, JDBC driver, or network**. We simply print the type names resolved by the compiler.

### 4.1. Sample Directory Layout

~~~text
project/
  src/
    com.example.report/
      module-info.java
      com/
        example/
          report/
            Main.java
~~~

**File `src/com.example.report/module-info.java`:**

~~~java
module com.example.report {
    requires java.sql;
}
~~~

**File `src/com.example.report/com/example/report/Main.java`:**

~~~java
package com.example.report;

import module java.sql;

public final class Main {
    private Main() { }

    public static void main(String[] args) {
        // java.sql exports package java.sql
        System.out.println(Connection.class.getName());

        // java.sql requires transitive java.logging
        System.out.println(Logger.class.getName());

        // java.sql requires transitive java.xml
        System.out.println(Document.class.getName());
    }
}
~~~

Expected output:

~~~text
java.sql.Connection
java.util.logging.Logger
org.w3c.dom.Document
~~~

**Explanation for each type:**

| Simple Name | Full Name | Why Is It Usable? |
| --- | --- | --- |
| `Connection` | `java.sql.Connection` | `java.sql` exports package `java.sql` |
| `Logger` | `java.util.logging.Logger` | `java.sql` `requires transitive java.logging`; package exported |
| `Document` | `org.w3c.dom.Document` | `java.sql` `requires transitive java.xml`; package exported |

This is not the result of "importing everything in the JDK"; it is **import-on-demand bounded by readable and exported modules**.

### 4.2. Running on JDK 23 — First Preview

**Requirement:** **JDK 23** compiler and launcher, where **JEP 476 is preview**.

From `project`:

~~~bash
java --version
javac --version

javac --enable-preview --release 23 \
      --module-source-path src \
      -d out23 \
      -m com.example.report

java --enable-preview --module-path out23 \
     -m com.example.report/com.example.report.Main
~~~

- `javac --enable-preview --release 23` enables preview features of **release 23**.
- `java --enable-preview` enables running class files that use preview features of that exact release.
- `--module-source-path src` and `-m com.example.report` tell the compiler where to locate module sources.
- `--module-path out23` specifies where compiled modules live at runtime.
- `requires java.sql;` is standard JPMS syntax, not something unlocked by the preview flag.

### 4.3. Running on JDK 25+ — Standard

**Requirement:** JDK 25, 26, or 27, where **JEP 511 is standard from JDK 25**.

~~~bash
javac --release 25 \
      --module-source-path src \
      -d out25 \
      -m com.example.report

java --module-path out25 \
     -m com.example.report/com.example.report.Main
~~~

No `--enable-preview` is needed for `import module`. On a JDK 26/27 compiler, `--release 25` remains a valid choice when targeting Java 25 APIs and language features.

**Do not take JDK 23 class files compiled with preview and run them on JDK 25/27**: preview class files are tied to their release; you must **recompile from source** using standardized syntax and APIs.

### 4.4. Inspecting the JDK's Own Descriptors

~~~bash
java --list-modules
java --describe-module java.sql
java --describe-module java.logging
java --describe-module java.xml
~~~

Observe `java.sql`'s `requires transitive` lines to `java.logging`/`java.xml` and its `exports`. Run these commands on the **actual JDK your project will use**, rather than relying solely on screenshots from an older release.

## 5. Negative Test: Delete `requires`, Keep `import module`

Replace the contents of `src/com.example.report/module-info.java` with:

~~~java
// INTENTIONALLY INVALID: missing requires java.sql.
module com.example.report {
}
~~~

Keep `Main.java`:

~~~java
import module java.sql;
~~~

Compile on JDK 25+:

~~~bash
javac --release 25 --module-source-path src \
      -d out-invalid -m com.example.report
~~~

**Expected:** the compiler rejects it because named module `com.example.report` **does not read `java.sql`**. Diagnostic details vary across compilers and vendors.

~~~text
module com.example.report
  -- requires java.sql;        [deleted]
  -- import module java.sql;   [only in Main.java]
                     |
               No read edge
                     |
                Compile error
~~~

**Proper fix:** restore `requires java.sql;` in `module-info.java`. Do not work around it by:

- Adding `import java.sql.*;`.
- Writing `java.sql.Connection` instead of `Connection`.
- Putting the JAR on the classpath to evade named-module rules.
- Using `--add-opens` or `--add-exports` as permanent workarounds.

Even when using fully qualified names, **the module readability requirement still applies**.

### 5.1. Testing the Same Error on Java 23

Pass `--enable-preview --release 23` when compiling. The compiler must still enforce the read-edge check. Preview unlocks only **syntax**, never bypassing JPMS rules.

## 6. `requires transitive` and a Library's Public API

Another scenario: library `com.example.catalog` has a public interface whose method returns `java.sql.Connection`. Client `com.example.cli` wants to use that method and type.

### 6.1. Module Graph

~~~text
com.example.cli
     |
     | requires com.example.catalog
     v
com.example.catalog
     |
     | requires transitive java.sql
     v
java.sql
     |
     +-- requires transitive java.logging
     +-- requires transitive java.xml
~~~

**Conditions:** `com.example.catalog` exports the package containing the public interface; `java.sql` exports the package containing `Connection`/`SQLException`. The client reads `catalog` and **inherits readability to `java.sql`**.

### 6.2. Project Structure

~~~text
project/
  src/
    com.example.catalog/
      module-info.java
      com/example/catalog/CatalogPort.java
    com.example.cli/
      module-info.java
      com/example/cli/Main.java
~~~

**`src/com.example.catalog/module-info.java`:**

~~~java
module com.example.catalog {
    exports com.example.catalog;
    requires transitive java.sql;
}
~~~

**`src/com.example.catalog/com/example/catalog/CatalogPort.java`:**

~~~java
package com.example.catalog;

import module java.sql;

public interface CatalogPort {
    Connection open() throws SQLException;
}
~~~

No JDBC driver is needed to **compile an interface**; no DB connection is made in this lesson.

**`src/com.example.cli/module-info.java`:**

~~~java
module com.example.cli {
    requires com.example.catalog;
}
~~~

**`src/com.example.cli/com/example/cli/Main.java`:**

~~~java
package com.example.cli;

import module com.example.catalog;

public final class Main {
    private Main() { }

    public static void main(String[] args) {
        System.out.println(CatalogPort.class.getName());
        System.out.println(Connection.class.getName());
        System.out.println(SQLException.class.getName());
    }
}
~~~

Expected output:

~~~text
com.example.catalog.CatalogPort
java.sql.Connection
java.sql.SQLException
~~~

### 6.3. Running on JDK 25+ (Standard)

~~~bash
javac --release 25 \
      --module-source-path src \
      -d out25 \
      -m com.example.catalog,com.example.cli

java --module-path out25 \
     -m com.example.cli/com.example.cli.Main
~~~

Role of each piece:

- Client `requires com.example.catalog`, so it **reads the library**.
- Library `exports com.example.catalog`, so **the public interface is accessible**.
- Library `requires transitive java.sql`, so **the client reads `java.sql`**.
- Client `import module com.example.catalog`, **importing public type names** from the library and its transitive modules.

### 6.4. Replace `requires transitive` with `requires` and Observe the Error

In the library:

~~~java
module com.example.catalog {
    exports com.example.catalog;
    requires java.sql; // No longer transitive.
}
~~~

The library still reads `java.sql`, yet **the client no longer automatically reads `java.sql`**. `Connection.class.getName()` in the client—or using signatures involving `Connection`—can be rejected by the compiler for missing readability.

**Three valid design choices:**

1. If `Connection` truly is **part of the public API**, the library keeps `requires transitive java.sql;`.
2. If JDBC is merely an **implementation detail**, the library keeps `requires java.sql;` and exports a facade/DTO that does not expose `Connection`.
3. If the client needs `java.sql` **independently of `catalog`**, the client declares `requires java.sql;` itself. That does not remove the responsibility to evaluate the library's API contract.

**Do not turn every `requires` into `requires transitive` just to avoid writing a dependency**: transitive readability declares a dependency propagated to users of your module's API and forms part of the module graph contract.

## 7. `exports`, `exports ... to`, and Accessibility

Example of a provider module:

~~~java
module com.example.provider {
    exports com.example.api;
    exports com.example.internalmodel to com.example.friend;
}
~~~

Another client:

~~~java
module com.example.client {
    requires com.example.provider;
}
~~~

In the client's `Main.java`:

~~~java
import module com.example.provider;
~~~

The import brings public types from `com.example.api` into the file, **not types from `com.example.internalmodel`** unless the client is `com.example.friend`.

| Situation | Readable? | Package Exported to Caller? | Can Use Public Type? |
| --- | --- | --- | --- |
| `requires provider` + `exports api` | Yes | Yes | Yes |
| `requires provider` + unexported package | Yes | No | No |
| `requires provider` + qualified export to another module | Yes | No | No |
| Public type in exported package, caller does not read provider | No | Yes | No |
| Non-public type in exported package | Yes | Yes | No (from outside package) |
| `import module provider` but named caller lacks `requires` | No | Any | Compile-time error |

**Module import never automatically opens private/internal APIs.** Encapsulation and Java access modifiers remain enforced.

### 7.1. `opens` Differs from `exports`

~~~java
module com.example.provider {
    exports com.example.api;
    opens com.example.persistence to com.example.framework;
}
~~~

- `exports` permits **compile-time access to public types** (subject to reads).
- `opens` permits **runtime deep reflection** as configured.
- `opens` **does not** make types in that package importable at compile time.

Hence `--add-opens` is not a valid fix for an invisible source type or an unreadable `import module`.

## 8. Unnamed Modules and Named Modules Are Not the Same

### 8.1. Classpath Programs

Without `module-info.java`, an application normally runs in the **unnamed module**, where readability is permissive: it reads **resolved modules**.

**`ReportMain.java` (JDK 25+):**

~~~java
import module java.sql;

public class ReportMain {
    public static void main(String[] args) {
        System.out.println(Connection.class.getName());
    }
}
~~~

~~~bash
javac --release 25 ReportMain.java
java ReportMain
~~~

On a full JDK with standard Java SE module resolution, this runs without `requires` because **the application has no named module descriptor**.

**Do not assume the unnamed module auto-resolves every third-party module on disk.** For custom modules, module path and root modules (`--add-modules` where appropriate) affect the module graph.

### 8.2. Do Not Carry Classpath Conclusions Verbatim to Named Modules

Adding `module-info.java` turns the application into a **named module** and puts readability relationships under the descriptor's control. If you import `java.sql` without `requires java.sql;`, the success of the classpath version proves nothing.

### 8.3. Automatic Modules

A JAR without a module descriptor placed on the module path becomes an **automatic module** with migration-friendly readability and exports. Its module name comes from its manifest or is derived from the artifact filename, which can change across vendor releases.

In long-lived code, determine the exact module name via:

~~~bash
jar --describe-module --file some-library.jar
~~~

`some-library.jar` is a placeholder. Do not build public module contracts on **guessed module names** or the broad temporary permissions of automatic modules.

## 9. `requires static` Is Not `import static`

JPMS also supports:

~~~java
module com.example.app {
    requires static com.example.optional;
}
~~~

Meaning: the dependency is **mandatory at compile time**, yet **optional at runtime**. This is not a static import and will not help when code unconditionally calls an API that requires that module at runtime.

| Syntax | Effect |
| --- | --- |
| `requires M;` | Adds a dependency/readability edge to M |
| `requires transitive M;` | Adds readability to M and forwards readability to clients reading the current module |
| `requires static M;` | Compile-time dependency, optional at runtime |
| `requires static transitive M;` | Combines modifiers; verify resolution/readability when M is optional |
| `import module M;` | On-demand import of accessible type names within **one compilation unit** |
| `import static p.T.method;` | Imports one static member; adds no module dependency |

If an optional module is absent at runtime yet executed code touches a class from it, linkage errors like `NoClassDefFoundError` can occur. Do not use `requires static` to pretend a mandatory dependency is optional.

## 10. Source Scope and Name Collisions

### 10.1. Imports Do Not Leak Across Files

~~~java
// File A.java
import module java.sql;
~~~

does not create an import in `B.java` in the same package. `requires java.sql;` (readability) applies module-wide, whereas `import module java.sql;` (name resolution) applies only to **file A**.

That is why you can encounter `cannot find symbol Connection` even when `module-info.java` already contains `requires java.sql;`: the file simply lacks an import or fully qualified name.

### 10.2. `List` Collision Between Two Modules

~~~java
// Intentionally ambiguous on JDK 25+, NOT a working template.
import module java.base;
import module java.desktop;

public class Ambiguous {
    List<String> values = List.of("a", "b");
}
~~~

`java.util.List` and `java.awt.List` share the simple name `List`. Fix with a specific import:

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class Unambiguous {
    List<String> values = List.of("a", "b");
}
~~~

Or write `java.util.List`. If this is a **named module**, you must also ensure it reads `java.desktop` (e.g., `requires java.desktop;`) for `import module java.desktop;` to be valid. In a CLI that does not use AWT, the cleanest fix is **not importing `java.desktop` at all**.

### 10.3. JDK 24 Adjusted Import Precedence Rules

**JEP 494 (JDK 24 second preview)** adjusted the precedence of **type-import-on-demand** over **module import**, and updated `java.se` to transitively require `java.base`.

These changes show why JDK 23 preview code may need semantic re-verification when upgrading JDKs. On JDK 25+, consult **JLS `7.5` of the current release** and prefer single-type imports when simple names collide.

### 10.4. Module Import Does Not Import Methods or Fields

~~~java
import module java.base;
~~~

makes `List`, `Map`, and `Collectors` usable by short name, yet does not allow calling `emptyList()` from `java.util.Collections` without a type qualifier. To do that, either add:

~~~java
import static java.util.Collections.emptyList;
~~~

or call `Collections.emptyList()`. Do not mistake `import module` syntax for a wildcard over every static member in a module.

## 11. `java.base` and `java.se` Are Two Special Cases

| Import | Meaning |
| --- | --- |
| `import module java.base;` | Public types in packages exported by `java.base` |
| `import module java.sql;` | Public types from `java.sql` and modules read transitively when reading `java.sql` |
| `import module java.se;` (JDK 24+) | Public types in Java SE modules aggregated/read transitively through `java.se` |
| No module import | `java.lang.*` is still implicitly imported in ordinary sources |

JDK 24 changed `java.se` to transitively require `java.base`; do not back-project statements about the Java 24+ Java SE aggregator onto the JDK 23 preview.

**Using `import module java.se;` by default in every file is discouraged**: wide imports increase name collisions and hide real module dependencies. In a named module, `import module java.se;` still requires the current module to **read `java.se`**, such as via an explicit `requires java.se;`.

A **compact source file** (standardized in JDK 25) has its own implicit `import module java.base;` mechanism; that **does not** give every ordinary `public class Main` an implicit module import.

## 12. Diagnosing Errors by Layer

| Message / Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| `module not found: M` | Module missing from graph or wrong module path | Artifact, module name, `--module-path` |
| `module ... does not read M` | Named module lacks read edge | `module-info.java`, `requires`, and transitive graph |
| `package p is not visible` | Not read or package not exported | `requires`, `exports` / qualified export |
| `cannot find symbol Connection` | Missing source import or inaccessible package | `import module`, specific imports, visibility |
| `reference to List is ambiguous` | Simple-name collision | Single-type import or fully qualified name |
| Reflection denied | `opens` / reflection access restrictions | Descriptor `opens` and proper reflection APIs |
| Compiles, but runtime lacks module | Different runtime image / optional dependency absent | Runtime `java --list-modules`, module path |
| Preview feature disabled | JDK 23/24 missing preview flags | `javac --enable-preview --release N` / `java --enable-preview` |
| JDK 23 preview class fails on JDK 25 | Preview binary bound to its release | Recompile on JDK 25+ |
| `import module` syntax unrecognized on JDK 21 | Feature did not exist yet | Use ordinary Java package imports |

**Common misdiagnosis:** using `--add-opens` to fix `module does not read` or `cannot find symbol`. `--add-opens` is primarily for runtime reflection; it neither replaces proper `requires` design nor turns unexported types into supported APIs.

### 12.1. Tools for Inspecting Modules

~~~bash
java --version
javac --version
java --list-modules
java --describe-module java.sql
jdeps --module-path out25 --module com.example.report --print-module-deps
~~~

`jdeps` is helpful for examining static bytecode/module dependencies. It neither fixes `module-info` automatically nor proves reflection or service loading will succeed; add integration tests as well.

### 12.2. `--add-modules`, `--add-reads`, `--add-exports`

- `--module-path`: **where to find modules**.
- `--add-modules`: adds **root modules to resolve** in the appropriate configuration.
- `--add-reads`: supplements a **read edge** at launch/compile time, helpful for compatibility diagnostics rather than replacing descriptor design.
- `--add-exports`: widens export access during migration, without making internal APIs a permanent public contract.
- `--add-opens`: opens for reflection, not a replacement for imports.

For **new code and clean JPMS**, fix **module descriptors and exports** properly instead of keeping workaround flags indefinitely.

## 13. Using `requires transitive` Based on API Surface

Ask before choosing `requires transitive`:

1. Does a public/protected signature of module A expose a **type from B**?
2. Do clients using A need to **read B** to understand, implement, or call the public API?
3. Can B be hidden behind A's own DTO or facade to reduce coupling?
4. Are B's module name and dependency version maintained stably?
5. Could packaging omit any required runtime/compile modules?

| Public API of A | Design Guidance |
| --- | --- |
| Public method returns `Connection` from `java.sql` | `requires transitive java.sql;` is usually justified |
| JDBC used only inside private persistence layer | `requires java.sql;` is typically sufficient |
| B is an optional compile-time annotation/module | Consider `requires static B;` + runtime tests |
| Client also uses B independently | Client can declare `requires B;` itself |
| A's API need not expose B | Export A's own abstraction/DTO; avoid public dependency on B |

**Maven/Gradle dependency graph ≠ JPMS readability graph**. A JAR downloaded in a dependency tree does not automatically create a read edge in a named module. Both the build graph **and** the module graph must align.

## 14. Upgrade Matrix: JDK 23 → Modern JDK

| JDK | Status of `import module` | Compile | Run |
| --- | --- | --- | --- |
| **23** | **JEP 476 first preview** | `javac --enable-preview --release 23` | `java --enable-preview` |
| **24** | **JEP 494 second preview** | `javac --enable-preview --release 24` | `java --enable-preview` |
| **25** | **JEP 511 final/standard** | `javac --release 25` | plain `java` |
| **26–27** | Standard | Pick `--release` supported by compiler | plain `java` |

To migrate **source written for JDK 23 preview** to **JDK 25+**, recompile and verify imports and ambiguous names. **Do not pass `javac --enable-preview --release 23` on JDK 25** expecting the compiler to retain an older release's language preview.

If a project must still support **Java 21**, the `import module` syntax does not exist there; use `import java.sql.Connection;` and standard Java imports rather than expecting JDK 21's `--enable-preview` to enable a Java 23 feature.

## 15. Design and Testing Checklist

| Step | What to Confirm |
| --- | --- |
| 1. Toolchain | Exact `java` / `javac` version, vendor, and flags |
| 2. Resolved modules | JDK/application modules are actually in the graph |
| 3. Readability | Named module has appropriate `requires` / read edges |
| 4. Export accessibility | Package exported to calling module; type is public |
| 5. Imports | Simple names are in scope and unambiguous |
| 6. Public API | `requires transitive` used only when dependency is genuinely public |
| 7. Runtime | Module path, services/providers, custom JDK image are complete |
| 8. Migration | Preview class files recompiled on newer JDK |
| 9. Tests | Both positive and negative compilation tests exist |
| 10. Scope | Not flipping every `requires` to transitive just to make code compile |

### 15.1. Suggested Test Cases

| ID | Scenario | Expected |
| --- | --- | --- |
| T01 | JDK 23 + `requires java.sql` + `import module java.sql` + preview | Compiles and runs successfully |
| T02 | JDK 23 same source without preview | Compiler rejects preview syntax |
| T03 | JDK 25+ same source, recompiled without preview | Compiles and runs successfully |
| T04 | Delete `requires java.sql` in named module | Compile fails because it does not read `java.sql` |
| T05 | Remove import, keep `requires`, use qualified type names | Compiles and runs |
| T06 | Import `Logger` and `Document` via `import module java.sql` | Sees types from transitive modules |
| T07 | Library `requires transitive java.sql`, client `requires library` | Client uses type `Connection` |
| T08 | Change library to plain `requires java.sql` | Client lacks transitive readability |
| T09 | Unexported package with public type | Caller cannot access it |
| T10 | `exports ... to friend`, caller is not friend | Cannot import package |
| T11 | Package only `opens` | Does not turn package into compile-time export |
| T12 | Import two modules containing `List` | Ambiguous; requires single-type import |
| T13 | Module import in file A; file B in same package lacks import | B does not inherit simple types |
| T14 | Unnamed module with `java.sql` resolved | Runs without `module-info` |
| T15 | Use module-import syntax targeting Java 21 | Compiler does not support it |
| T16 | Run JDK 23 preview class file on JDK 25 | Not portable; requires recompilation |
| T17 | Runtime missing optional module | Linkage error possible if code touches it |
| T18 | `java --describe-module java.sql` | Displays actual `requires transitive` and `exports` |

These outcomes are **expectations for learners to verify on their own JDK tooling**, not claims that every compilation and test run was executed while writing this text.

## 16. Self-Practice Exercises

**Exercise 1 — Definitions:** Explain the differences among `requires M;`, `requires transitive M;`, and `import module M;` using a two- or three-module diagram.

**Exercise 2 — Missing readability error:** Compile the `com.example.report` example after removing `requires java.sql;`. Why doesn't `import module java.sql;` fix the error?

**Exercise 3 — `java.sql` relationships:** Run `java --describe-module java.sql`, find two transitive dependencies, and explain why `Logger` and `Document` can be written in short form.

**Exercise 4 — Transitive library:** Build the `catalog` and `cli` modules from Section 6; change `requires transitive` to `requires` and predict where the compiler reports an error.

**Exercise 5 — Facade:** Refactor public API `Connection open()` to `CatalogRecord find(String id)` so JDBC stays an implementation detail. Explain when plain `requires java.sql;` suffices.

**Exercise 6 — Qualified exports:** Describe the outcome of `import module provider;` in a friend module versus a non-friend client module.

**Exercise 7 — `opens`:** Design a framework requiring reflection into a persistence package; distinguish `opens` from a public source API export.

**Exercise 8 — Unnamed module:** Run `ReportMain.java` on the classpath and then convert it into a named module. Record every change required.

**Exercise 9 — Ambiguous names:** Use both `java.util.List` and `java.awt.List` in one source file; fix the ambiguity with a specific import without distorting the module graph.

**Exercise 10 — Import scope:** Create two source files in the same package, only one containing `import module java.sql;`. Show that the other file still needs its own import or a qualified type name.

**Exercise 11 — `requires static`:** Create an optional compile-time module and omit it at runtime. State the risk if executed code actually loads a type from that module.

**Exercise 12 — Version migration:** Run both JDK 23 preview and JDK 25 standard, noting the differing compiler and launcher flags. Why can't JDK 23 preview class files be reused on a newer JVM?

**Exercise 13 — Inspecting the module graph:** Use `jdeps` and `jar --describe-module` on artifacts in a JPMS project, comparing against `module-info.java`.

**Exercise 14 — Preventing over-importing:** Why shouldn't `import module java.se;` be the default convention for every application? Give an example of type-name ambiguity.

**Exercise 15 — Classifying errors:** Distinguish module not found, module does not read, package not exported, and ambiguous simple name. Build a troubleshooting checklist for each.

## 17. Official Sources

1. [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): first introduced in JDK 23.
2. [Oracle JDK 23 — Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html): semantics and version-specific preview guide.
3. [Oracle JDK 23 — Preview JLS Module Import](https://docs.oracle.com/en/java/javase/23/docs/specs/module-import-declarations-jls.html): compile-time error when imported module is not readable, and transitive import scope.
4. [OpenJDK JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): changes in JDK 24.
5. [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): standardized in JDK 25.
6. [Java SE 25 JLS `7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): official rules on public exported types, readable modules, and transitive imports.
7. [Java SE 25 JLS `7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `requires transitive`, `exports`, `opens`.
8. [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): final `java.base`/`java.sql` examples.
9. [Oracle JDK 23 — java.lang.module](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/module/package-summary.html): module resolution and readability graph.
10. [Oracle JDK 25 — java.lang.module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): semantics of `requires transitive` and automatic modules.
11. [Oracle JDK 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--module-source-path`, and module compilation.
12. [Oracle JDK 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--add-modules`, `--add-reads`, and `-m`.
13. [Oracle JDK 25 — jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): dependency analysis and `--print-module-deps`.
14. [Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): tracking JEP 476/494/511 into modern JDKs.

**Remember:** `import module M;` only **imports type names at the source-file level**; it creates no read edge. For a **named module**, `requires`/`requires transitive` in `module-info.java` must make the imported module **readable**, and `exports` must make packages **accessible**, before imports let you write simple type names. `requires transitive` belongs where a module's **public API** exposes types from a dependency to clients; do not overuse it. Module import was **preview in JDK 23/24 but standard from JDK 25**, so use the standardized syntax on modern runtimes, recompile preview sources when upgrading, and inspect the module graph rather than masking broken descriptors with workaround flags.
