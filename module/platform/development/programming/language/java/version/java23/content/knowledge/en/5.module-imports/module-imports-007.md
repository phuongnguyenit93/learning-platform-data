# Impact of `requires transitive` on the Set of Imported Types

## 1. Objectives and Modern Java Context

This lesson belongs to the **Import module** chapter of the `JAVA_VERSION_JAVA23` module. Its focus is understanding **why a single `import module M;` statement can bring type names from multiple modules into scope**, primarily due to **`requires transitive`** edges in the Java Platform Module System (JPMS) graph. This mechanism allows using a module's API alongside the public types that API depends on, without **breaking module boundaries or automatically importing the entire dependency graph**.

After this lesson, learners will be able to:

1. Distinguish `requires`, `requires transitive`, `exports`, `exports ... to`, and `import module` in terms of **readability**, **accessibility**, and **imported simple names**.
2. Accurately compute the set of `public` types imported on demand from the named module and modules read through transitive edges.
3. Explain why `import module java.sql;` allows using types from `java.sql`, `java.logging`, `java.transaction.xa`, and `java.xml` without importing each package separately.
4. Prove that a plain `requires M5;` **does not cause M5's packages to be indirectly imported**, even if M5 exports public packages to everyone.
5. Verify qualified exports, type accessibility, name ambiguity, and the impact of changing `requires` to `requires transitive`.
6. Compile and run Java 23 preview examples, then migrate to Java 25+ where module imports are a standard feature.
7. Evaluate changes to the module graph, ABI/API contracts, build tools, and compatibility risks before adopting broad module imports.

> **Knowledge still valid as of November 29, 2026:** `import module ...;` was introduced in **JDK 23 — JEP 476 (preview)**; JDK 24 continued with **JEP 494 (second preview)**; since **JDK 25 — JEP 511**, module import declarations have been **final/standard**, continuing in JDK 26/27. Therefore **no `--enable-preview` is needed on JDK 25+ when using this feature alone**. JDK 23 is a non-LTS release past its normal update cycle: Java 23 commands in this lesson are for **lab environments**, while production applications should use a vendor-supported JDK and test on that exact release. Do not carry JDK 23 preview class files unmodified onto newer JDKs.

**Core idea:** `requires transitive` has been a stable part of JPMS since Java 9; what is new in Java 23 is that **module import declarations** leverage readability/transitive-dependency metadata to expand the **on-demand type-name set**. Do not call `requires transitive` itself a preview feature.

## 2. Distinguishing Dependency, Readability, Export, and Import

The four mechanisms below are not synonymous:

| Mechanism | Where Placed? | Effect | What It Does Not Do? |
|---|---|---|---|
| `requires M;` | `module-info.java` of a named module | Current module **reads M** and uses M's exported types (with appropriate import/qualified name) | Does not automatically make other modules reading the current module read M |
| `requires transitive M;` | `module-info.java` | Current module reads M; **other modules reading the current module also read M** per JPMS rules | Does not export M's internal packages; does not automatically put type names in source scope |
| `exports p;` | `module-info.java` of the module declaring package p | Allows reading modules to access **public types** in p | Does not make `package-private`/private types public |
| `exports p to A;` | `module-info.java` | Allows only target modules (e.g., A) to access exported public types of p | Does not open p to every module |
| `import module M;` | A Java compilation unit: `.java` or `module-info.java` as permitted | **On-demand imports** public top-level types from packages exported by M and modules read **by reading M** | **Does not** add `requires`/`exports` to the module graph or create new runtime dependencies via an import statement |
| `import p.Type;` | Java source | Single-type import, bringing `Type` directly into source scope | Does not make the module containing p readable |
| `import p.*;` | Java source | On-demand import of accessible types in one package | Does not expand to other packages in the same module |

**Three independent questions must be answered in order:**

1. **Readability:** does the module currently being compiled read the module defining the type?
2. **Accessibility:** is that package `exports`-ed to the current module, and is the type `public`, top-level, and accessible?
3. **Import/lookup:** is the simple name (such as `Logger`) in imports, the same package, Java's implicit imports, or another scope? Are there name collisions?

Using a **fully qualified name** avoids needing to import a simple name, but **does not bypass** readability or `exports`. Using `import module` puts simple names into scope, but **cannot reach `internal` packages by "importing broadly"**.

### 2.1. Exact Definition per the JLS

A declaration:

```java
import module M;
```

**imports on demand `public` top-level classes and interfaces** in:

1. **Packages exported by M to the compilation unit/module using it**.
2. **Packages exported by other modules to the compilation unit/module using it**, when the current module reads those other modules **by virtue of reading M**, along `requires transitive` edges.

If a module along a `requires transitive` chain itself uses `requires transitive` to another module, the effect **propagates recursively**. Still, importing remains constrained by `exports`/qualified exports and readability in the actual resolved module graph.

**On-demand nature:** importing does not eagerly load all classes, instantiate types, change runtime class-loading semantics, or copy bytecode into the application. Type names are looked up only when source code uses a simple name. Just like `import java.util.*;`, `*` never means "import every subpackage".

## 3. Intuitive Graph: Transitive Edges vs Plain Edges

Suppose we have these named modules:

```text
                  requires transitive
   app.M0  ----requires---->  facade.M1  ----------------->  shared.M4
                                 |
                                 | requires (plain)
                                 v
                             internal.M5

facade.M1:
  exports facade.api;                 -> public to readers of M1
  exports facade.friend to app.M0;    -> only app.M0
  exports facade.partner to other.M;  -> not exported to app.M0

shared.M4:
  exports shared.api;

internal.M5:
  exports internal.api;
```

In a source file of `app.M0`:

```java
import module facade.M1;
```

Assuming `app.M0` reads `facade.M1` and the full graph resolves, the type names visible through the module import are:

| Package | Owning Module | Reason Imported or Not Imported |
|---|---|---|
| `facade.api` | facade.M1 | **Imported**: M1 exports unconditionally |
| `facade.friend` | facade.M1 | **Imported**: qualified export specifically to app.M0 |
| `facade.partner` | facade.M1 | **Not imported**: exported only to other.M, not app.M0 |
| `shared.api` | shared.M4 | **Imported**: M1 `requires transitive` M4, so app.M0 reads M4 via reading M1 |
| `internal.api` | internal.M5 | **Not automatically imported**: M1 only plain-`requires` M5, not transitive |

**Important trap:** `internal.api` in M5 may be public/exported, yet **app.M0 does not automatically read M5 just because it reads M1**. Even if app.M0 declares its own `requires internal.M5;` separately so it can use M5's exported types with an explicit import, **`import module facade.M1;` still will not automatically import M5 solely due to that independent dependency**.

This is the distinction between:

- **Reading module M5** because the app directly requires it.
- **M5 being read *by virtue of reading M1*** along a transitive edge.

Only the second case contributes to the implicit import set of `import module M1;`.

### 3.1. One More Transitive Hop

If `shared.M4` declares:

```java
module shared.M4 {
    requires transitive extra.M6;
    exports shared.api;
}
```

and `extra.M6` `exports extra.api;`, then `app.M0` reads `extra.M6` **through the transitive chain** `app.M0 → M1 → M4 → M6`. In that case `import module facade.M1;` brings public types from `extra.api` into on-demand import as well.

Conversely, changing the `M4 → M6` edge to a plain `requires extra.M6;` **stops expansion right there**. `extra.M6` may still be resolved/observed elsewhere at runtime, yet **is not added to the import set from M1**.

## 4. Real Example in Java SE 23: `import module java.sql;`

In Oracle JDK 23, **module `java.sql`** directly contains packages such as `java.sql` and `javax.sql`, and declares dependencies:

```java
module java.sql {
    requires transitive java.logging;
    requires transitive java.transaction.xa;
    requires transitive java.xml;
    // Direct exports java.sql and javax.sql appear in the real descriptor.
}
```

This is a **simplified diagram**, not the full JDK `module-info.java`. Those three transitive edges are useful because JDBC APIs reference types from logging, transaction/XA, and XML.

Diagram:

```text
                         java.sql
                /------------|--------------\
               /             |               \
 requires transitive  requires transitive  requires transitive
        |                    |                  |
        v                    v                  v
 java.logging       java.transaction.xa       java.xml
 java.util.logging  javax.transaction.xa     javax.xml.parsers
                                            javax.xml.xpath
```

Therefore, a single line:

```java
import module java.sql;
```

allows recognizing these simple names:

| Simple Name | Canonical Name | Actual Owning Module | Import Source |
|---|---|---|---|
| `Driver` | `java.sql.Driver` | `java.sql` | Direct export of `java.sql` |
| `DataSource` | `javax.sql.DataSource` | `java.sql` | Direct export of `java.sql` |
| `Logger` | `java.util.logging.Logger` | `java.logging` | `java.sql` `requires transitive java.logging` |
| `XAResource` | `javax.transaction.xa.XAResource` | `java.transaction.xa` | `java.sql` `requires transitive java.transaction.xa` |
| `DocumentBuilderFactory` | `javax.xml.parsers.DocumentBuilderFactory` | `java.xml` | `java.sql` `requires transitive java.xml` |
| `XPath` | `javax.xml.xpath.XPath` | `java.xml` | `java.sql` `requires transitive java.xml` |

### 4.1. Complete Java File, No Real JDBC Driver Needed

Create **`TransitiveSql23.java`** in your practice folder:

```java
import module java.sql;

public final class TransitiveSql23 {
    public static void main(String[] args) throws Exception {

        // Two types exported directly by java.sql.
        Driver driver = null;
        DataSource source = null;

        // Three types exported by modules via requires transitive.
        Logger logger = Logger.getLogger("demo.module-import");
        XAResource xa = null;
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        System.out.println("Driver is null: " + (driver == null));
        System.out.println("DataSource is null: " + (source == null));
        System.out.println("Logger name: " + logger.getName());
        System.out.println("XAResource is null: " + (xa == null));
        System.out.println("XML factory available: " + (factory != null));
    }
}
```

**What makes this example instructive:** the source contains no `import java.util.logging.Logger;`, `import javax.transaction.xa.XAResource;`, or `import javax.xml.parsers.DocumentBuilderFactory;`. The names `Logger`, `XAResource`, and `DocumentBuilderFactory` are an **indirect** consequence of transitive dependencies rather than being defined inside `java.sql`. The example makes no DB connection, requires no login, and needs no external JDBC driver.

### 4.2. Running in a Java 23 Lab

Verify the shell uses **JDK 23 for both compiler and runtime**:

```bash
java --version
javac --version

javac --enable-preview --release 23 TransitiveSql23.java
java --enable-preview TransitiveSql23
```

Expected:

```text
Driver is null: true
DataSource is null: true
Logger name: demo.module-import
XAResource is null: true
XML factory available: true
```

`DocumentBuilderFactory` provider implementations may vary by JDK/vendor; the application needs `java.xml` in the runtime image. If using a custom `jlink` image or provider configuration, test on that exact runtime.

On Windows PowerShell, the same commands work once `java`/`javac` are on `PATH`. If the compiler reports a preview error, verify `javac --version` is genuinely 23, `--enable-preview --release 23` flags are present, and the source is not being compiled by a different JDK inside an IDE or Gradle.

**Why is `java --enable-preview` needed?** In Java 23, `import module` was still in preview (JEP 476); class files using preview features carry **major 67, minor 65535**. Java 23 preview classes run only on Java 23 with preview enabled—you **cannot** copy that preview binary to Java 25/27 and enable preview on the newer version to run it.

### 4.3. Java 25+ — Standardized API

If the application uses JDK 25 or a newer **vendor-supported** release, the same `TransitiveSql23.java` source can normally compile and run as:

```bash
javac TransitiveSql23.java
java TransitiveSql23
```

**No `--enable-preview` is needed for module imports** on Java 25+. When migrating from Java 23 preview, **recompile from source** on the target JDK, update build scripts, and run tests. Do not run a JDK 25 compiler with `--enable-preview --release 23` trying to emit Java 23 preview bytecode—each release's preview mode can only be enabled on a **JDK of that same release**.

## 5. What `requires transitive` Does NOT Do

Five common misconceptions to eliminate immediately:

1. **Does not auto-import static methods/fields** of classes in the module. `import module java.sql;` imports **top-level types** on demand; it does not replace `import static java.lang.Math.*;`.
2. **Does not open unexported packages**. `requires transitive M` only propagates readability; it grants no entry into `internal` packages.
3. **Does not elevate member visibility**. A public type can still have private/package-private members; module import does not alter Java access control.
4. **Does not auto-import modules under plain `requires`**. Do not traverse every edge in the module graph ignoring whether it is marked `transitive`.
5. **Does not resolve name collisions**. Broad imports can make simple names like `List`, `Element`, `Date`, or `Module` collide. Use single-type imports or fully qualified names when needed.

A `public` type inside a package that is only `opens`-ed and not `exports`-ed still **does not become compile-time accessible**. `opens` concerns runtime reflective access and does not replace `exports`. If a library declares `exports p to A;`, only A (and any other listed target modules) can read public types in that package under JPMS rules.

## 6. Four-Module Graph Lab: One Transitive Edge, One Plain Edge

This lab proves the rule using a **custom JPMS project**, without relying on external libraries beyond the JDK. Name the modules by DNS convention and split them into four modules:

```text
                      requires
com.example.app --------------------> com.example.api
                                            |
                      requires transitive   |   requires (plain)
                         +------------------+------------------+
                         |                                     |
                         v                                     v
                com.example.types                   com.example.hidden
                 exports types                      exports hidden

App only declares requires com.example.api.
App source only uses import module com.example.api.
```

### 6.1. Source File Tree

In your personal practice directory (do not add files to the knowledge module), create:

```text
src/
  com.example.types/
    module-info.java
    com/example/types/Widget.java
  com.example.hidden/
    module-info.java
    com/example/hidden/HiddenService.java
  com.example.api/
    module-info.java
    com/example/api/ApiService.java
  com.example.app/
    module-info.java
    com/example/app/Main.java
```

**Module A — public types (API type).**

File `src/com.example.types/module-info.java`:

```java
module com.example.types {
    exports com.example.types;
}
```

File `src/com.example.types/com/example/types/Widget.java`:

```java
package com.example.types;

public final class Widget {
    private final String label;

    public Widget(String label) {
        this.label = label;
    }

    public String label() {
        return label;
    }
}
```

**Module B — implementation dependency, plain `requires` only.**

File `src/com.example.hidden/module-info.java`:

```java
module com.example.hidden {
    exports com.example.hidden;
}
```

File `src/com.example.hidden/com/example/hidden/HiddenService.java`:

```java
package com.example.hidden;

public final class HiddenService {
    public String marker() {
        return "internal";
    }
}
```

**Note:** even though the package is named `hidden`, this lab intentionally **exports it publicly** to isolate the effect of **plain `requires`** from the effect of **`exports`**. In a production library, an internal implementation package normally **would not be exported**. Folder/package names carry no access-control effect; only `module-info.java` and modifiers govern access.

**Module C — façade API, holding both dependency kinds.**

File `src/com.example.api/module-info.java`:

```java
module com.example.api {
    requires transitive com.example.types;
    requires com.example.hidden;

    exports com.example.api;
}
```

File `src/com.example.api/com/example/api/ApiService.java`:

```java
package com.example.api;

import com.example.hidden.HiddenService;

public final class ApiService {
    public String status() {
        return "api:" + new HiddenService().marker();
    }
}
```

**Module D — application requiring only the façade.**

File `src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.api;
}
```

File `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import module com.example.api;

public final class Main {
    public static void main(String[] args) {
        ApiService service = new ApiService();
        Widget widget = new Widget("ok");

        System.out.println(service.status());
        System.out.println(widget.label());

        // ERROR TEST: uncomment the line below:
        // HiddenService hidden = new HiddenService();
    }
}
```

**Why does `Widget` work?** `Widget` is a public top-level type in `com.example.types`, exported by `com.example.types`; `com.example.api` requires `com.example.types` via `requires transitive`, and `app` reads `com.example.api`. Therefore `import module com.example.api;` imports both `ApiService` (directly) and `Widget` (indirectly).

**Why is `HiddenService` not imported?** `com.example.api` uses only a plain `requires com.example.hidden`. `app` does not automatically read that module by reading `com.example.api`; `import module com.example.api;` does not make simple name `HiddenService` available.

### 6.2. Compiling and Running on JDK 23 (Preview)

On JDK 23, verify versions first:

```bash
java --version
javac --version

javac --enable-preview --release 23 \
    --module-source-path src \
    -d out \
    -m com.example.types,com.example.hidden,com.example.api,com.example.app

java --enable-preview \
    --module-path out \
    -m com.example.app/com.example.app.Main
```

On Windows PowerShell, put each command on a single line (without POSIX `\` line continuations):

```powershell
javac --enable-preview --release 23 --module-source-path src -d out -m com.example.types,com.example.hidden,com.example.api,com.example.app
java --enable-preview --module-path out -m com.example.app/com.example.app.Main
```

Expected result:

```text
api:internal
ok
```

With multi-module compilation using `-m`, `javac` locates each module inside `--module-source-path src`. No dependency manager is required just to run this lab; in real projects, Maven/Gradle still handle dependencies, module paths, and plugin/compiler/test JVMs.

If the command reports `module not found`, verify folder names match module names, `module-info.java` files are correct, all modules are compiled together, and sources sit under `src/<module-name>/...`. If `javac` reports a preview error, verify JDK 23 compiler and flags; if runtime rejects the preview class, verify `java --enable-preview` and the matching JDK 23 JVM.

### 6.3. Running on Standardized JDK 25+

On JDK 25 or a newer release supporting standard `import module`, recompile **from source**:

```bash
javac --module-source-path src \
    -d out25 \
    -m com.example.types,com.example.hidden,com.example.api,com.example.app

java --module-path out25 \
    -m com.example.app/com.example.app.Main
```

Do not pass `--enable-preview` solely for module imports on JDK 25+, and do not reuse `67.65535` class files from the Java 23 preview build. Newer JDKs can introduce their own compiler/module changes, so **rebuild and rerun your regression suite** instead of assuming old preview binaries stay valid.

## 7. Three Negative Tests for `requires`, `requires transitive`, and `exports`

In your lab directory, run each experiment one at a time and then **restore the original file**. No `-XX` runtime flags are needed to investigate compile-time module-graph errors.

### 7.1. Experiment A: Change Transitive to Plain `requires`

In `src/com.example.api/module-info.java`, change:

```diff
-requires transitive com.example.types;
+requires com.example.types;
```

Rebuild from source using the command from Section 6.2 or 6.3. Because `app` only has `requires com.example.api;` and `import module com.example.api;`, **`Widget` is no longer imported from `types`**, nor does `app` inherit readability to `types` via the façade.

The error typically looks like:

```text
cannot find symbol
  symbol: class Widget
```

**Best fix when `types` belongs to the façade's public API:** keep `requires transitive com.example.types;`. If `types` is merely an internal detail, keep plain `requires` and **do not design `app`'s source to rely on `Widget` through the façade**; if `app` needs it directly, let `app` declare `requires com.example.types;` and import it properly.

**Do not choose `requires transitive` just to save import lines in one file**: it publishes a dependency forwarded to consumers of your module's API and becomes part of your module-graph contract.

### 7.2. Experiment B: Add Plain `requires` for `hidden` in `app`

Keep `com.example.api` as originally written. In `com.example.app/module-info.java`, add:

```java
module com.example.app {
    requires com.example.api;
    requires com.example.hidden;
}
```

**What changes:** `app` can now use `com.example.hidden.HiddenService` since the package is exported. Even so, **`import module com.example.api;` still does not import the name `HiddenService`**. To use its simple name, you need a matching import:

```java
import com.example.hidden.HiddenService;
// Or on a supporting JDK:
import module com.example.hidden;
```

Or write the full name at the use site:

```java
com.example.hidden.HiddenService hidden =
        new com.example.hidden.HiddenService();
```

**Explanation:** `app` reads `hidden` via **`app`'s own `requires`**, not **by virtue of reading `api`**. The module import rule does not arbitrarily widen to "every module `app` happens to read has its type names imported by `import module api`".

### 7.3. Experiment C: Module Does Not Export Package

Restore the original module graph, then remove the line:

```java
exports com.example.types;
```

from `com.example.types`'s `module-info.java`. Keep `requires transitive com.example.types;` in `api`. `app` still reads `types`, **yet `Widget` is no longer accessible** via `import module api` because the package is unexported.

Likewise, if changed to a qualified export targeting a different module:

```java
exports com.example.types to com.example.other;
```

and `app` is not among the target modules, `Widget` remains inaccessible to `app`. This example is schematic: `com.example.other` must exist or the compiler may warn about a missing target module during practice.

**Summary of the three tests:**

| Condition | `Widget` in `app` via `import module api`? | Reason |
|---|---|---|
| `api requires transitive types`; `types exports package` | **Yes** | Readability + export + on-demand import |
| `api` plain `requires types`; `types exports package` | **No** | No transitive readability through `api` |
| `api requires transitive types`; `types` does not export package | **No** | Readability holds, accessibility fails |
| `api requires transitive types`; `types exports ... to app` | **Yes**, if `app` matches qualified export targets | Exported specifically to target module |
| `app` separately `requires hidden` while only `import module api` | **Does not auto-import `HiddenService`** | Separate readability does not imply import via `api` |

## 8. Qualified Exports and Two Kinds of Limits

A standard example in the JDK 23 JLS assumes a compilation unit in `M0` contains:

```java
import module M1;
```

with module descriptors:

```java
module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;
    requires transitive M4;
    requires M5;
}

module M4 {
    exports p10;
}

module M5 {
    exports p11;
}
```

These declarations represent **separate `module-info.java` schematics**, not multiple `module` blocks in one real Java file.

**On-demand types imported into M0:**

- `p1`: **yes**, publicly exported by M1.
- `p2`: **yes**, qualified export specifically to **M0**.
- `p3`: **no**, exported only to M3.
- `p10`: **yes**, M1 `requires transitive M4` and M4 exports `p10`.
- `p11`: **no**, M1 only plain-`requires M5`.

This sample closely follows **JLS §7.5.5**. Beyond packages, to determine whether a type can be referenced by simple name, also verify the **type is `public`**, top-level, not shadowed by another declaration, and free of import ambiguity.

### 8.1. `opens` Does Not Replace `exports`

```java
module com.example.types {
    opens com.example.types;
}
```

`opens` enables conditional deep reflection, **not** compile-time access to a package's public types like `exports`. A module import **cannot** exploit `opens` to bring unexported types into source code.

### 8.2. `exports ... to` Is a Contract with an Exact Module Name

If module `app` is renamed from `com.example.app` to `com.example.client`, a qualified export `exports p to com.example.app;` **does not carry over** to the new module name. Module names in `module-info.java` are part of the contract; renaming a module can cut off access even when `import module ...;` stays unchanged.

For applications in the **unnamed module** on the classpath, qualified exports to a specific named module also **do not open by default to the unnamed module**. Never claim that "any `import module M` grabs all qualified exports"—you must evaluate the *current module*.

## 9. Name Ambiguity: Transitive Import Is Still On-Demand Import

When a module exports multiple packages (or pulls in transitive exports), identically named types can collide. Take the classic case:

```java
import module java.base;
import module java.desktop;

// Cannot automatically tell whether List means java.util.List or java.awt.List.
public final class Lists23 {
    List list;
}
```

Both `java.base` and `java.desktop` define a public type with simple name `List`. Writing bare `List` triggers **reference to List is ambiguous**.

**Most reliable fix:** a single-type import:

```java
import module java.base;
import module java.desktop;
import java.util.List;

public final class Lists23 {
    List<String> data = List.of("a", "b");
    java.awt.List awtList; // Full name; does not require instantiating.
}
```

The single-type import `java.util.List` resolves the ambiguity of `List`; `java.awt.List` remains usable via its canonical name. If the file needs no AWT, simply **do not import `java.desktop`**: broad module imports rarely fit libraries with small API surfaces and strict readability needs.

### 9.1. Even a Single Module Import Can Introduce Collisions

`java.desktop` itself exports both `javax.swing.text.Element` and `javax.swing.text.html.parser.Element`. Therefore:

```java
import module java.desktop;

class AmbiguousElement23 {
    Element element;
}
```

can be ambiguous even with **a single** module import. A specific package import or single-type import disambiguates it; never alter `requires transitive` for a type-name collision.

### 9.2. Differences Between JDK 23 and JDK 24 in Import Precedence

Under JEP 494, Java 24 added the rule that **type-import-on-demand declarations shadow module import declarations** for the same simple type name. That rule carries forward into finalized Java 25.

**Do not assume JDK 24/25 on-demand precedence applies verbatim to the JDK 23 preview** without checking the corresponding preview JLS. A **single-type import** or **fully qualified name** remains the clearest, most version-resilient way to prevent name collisions. In migration testing, compile on the **exact target JDK** and include ambiguous test cases.

## 10. Special Case `java.se`: Version 23 Differs from 24+

`java.se` is an **aggregator module**: it exports no packages directly, but declares `requires transitive` on many Java SE modules. In principle, `import module java.se;` imports types from those modules whenever `java.se` is actually readable/resolved.

**However, there is an important historical change:**

- **JDK 23:** `java.se` **did not yet have `requires transitive java.base;`**. You cannot claim `import module java.se;` in JDK 23 guarantees importing **every Java SE package including `java.util`**.
- **JDK 24 — JEP 494:** JPMS permitted `requires transitive java.base;`, and `java.se` was updated to use it.
- **JDK 25+ — JEP 511 final:** `import module java.se;` can import the entire Java SE API via the transitive graph once `java.se` is resolved.

Example for JDK 25+:

```java
import module java.se;

public class AllSe {
    List<String> names = List.of("java", "modules");

    public static void main(String[] args) {
        System.out.println(new AllSe().names);
    }
}
```

For a classpath/unnamed-module program, ensure the aggregator module is in the resolved module graph:

```bash
javac --add-modules java.se AllSe.java
java --add-modules java.se AllSe
```

**Caution:** `java.se` is not in the default root module set of the unnamed module in typical configurations, so `--add-modules java.se` is meaningful here; it is not a preview flag. If the module is absent from a custom runtime image, adding a command-line flag cannot summon a module that isn't in the image.

In most large applications, importing **all of Java SE** makes the simple-name space huge and collision-prone. `import module java.sql;` or deliberate single-type imports are usually easier to review; pick an import style matching project conventions.

## 11. Reasoning Workflow and Auditing Real Source Code

When you see `import module M;` in a pull request, do not blindly expand it to every package in the dependency tree. Follow a principled procedure:

**Step 1 — Identify the compilation unit and current module.**

- If source belongs to a **named module**, inspect its `module-info.java`.
- Ordinary source on the classpath belongs to the **unnamed module**, with its own root module resolution.
- If a module import appears in `module-info.java`, the descriptor itself is the compilation unit; apply readability/export rules for the module being declared.
- Check the JDK feature release: **23 preview**, **24 preview**, **25+ final**.

**Step 2 — Verify M is readable.**

- A named module usually needs `requires M;`, or reads M via another `requires transitive` chain; JPMS resolution must succeed.
- `import module M;` **does not replace** `requires M;` in a module descriptor.
- An unnamed module needs M to be a **resolved/readable module**; `--add-modules` may be required, e.g., for aggregator `java.se`.

**Step 3 — Collect M's exported packages.**

Include only packages M publicly `exports` or `exports ... to <current-module>`. Within each package, only accessible `public top-level class/interface types` are eligible for on-demand import.

**Step 4 — Follow `requires transitive` edges.**

For modules read by the current module **by reading M**, continue along transitive edges—never follow plain `requires` edges to auto-import additional packages. Each involved module must still be resolved, and its exported packages are still filtered for the target module.

**Step 5 — Return the set of *potentially* imported type names.**

When a `SimpleName` is actually used, the compiler also enforces scope, shadowing, ambiguity, and accessibility rules. "Imported on demand" does not mean every simple name resolves unconditionally.

**Step 6 — Verify real build and behavior.**

Build on the **target JDK**; test named/unnamed module setups, custom runtime images, module paths, preview migration, collisions, and class-file versions.

### 11.1. Three-Layer Decision Table

| Readable? | Package Exported to App? | Does `import module M` Add SimpleName to Imports? |
|---|---|---|
| No | Even with `exports p;` | **No** — readability is required first |
| Yes, directly on M | Yes | **Yes**, if type is public/top-level and not blocked by scope rules |
| Yes, via `requires transitive` chain from M | Yes | **Yes**, per indirect export rules |
| Yes, only because app separately `requires M5` | Yes | **Not automatically from an unrelated `import module M`** |
| Yes | `exports p to Other`, not to app | **No** — qualified export blocks it |
| Yes | Not exported, only `opens p` | **No** — reflective `opens` is not a compile-time export |
| Yes | Public exported package, package-private type | **No** — type lacks accessibility |

### 11.2. Tools for Inspecting the Module Graph

Run on your actual JDK (the path invoked in the terminal must match the real runtime):

```bash
java --list-modules
java --describe-module java.sql
java --describe-module java.logging
java --describe-module java.xml
java --describe-module java.transaction.xa
```

`--describe-module` output shows `requires transitive java.logging`, `requires transitive java.xml`, `requires transitive java.transaction.xa`, and exported packages. Checking the **actual descriptor** beats guessing from JAR filenames or outdated diagrams.

To inspect module resolution at startup:

```bash
java --show-module-resolution \
    --enable-preview TransitiveSql23
```

The line above is for the **JDK 23 lab** with `TransitiveSql23.class` compiled as in Section 4. Debug output need not match byte-for-byte across vendors. On JDK 25+ running rebuilt source, omit `--enable-preview`. `java --show-module-resolution` reports runtime module resolution; it **does not list every simple name the compiler imported**.

For the lab's named modules:

```bash
java --describe-module com.example.api \
    --module-path out
```

Depending on the launcher, placing `--module-path out` before `--describe-module com.example.api` can be clearer:

```bash
java --module-path out --describe-module com.example.api
```

Check the output: `requires transitive com.example.types` and `requires com.example.hidden`. If a transitive edge is missing from the real descriptor, the compiler has no basis to propagate types as expected.

## 12. API Design: When to Use `requires transitive`?

Do not treat `requires transitive` as an "import everything mode" to save a few source lines. It **publishes a propagated dependency** in the module contract.

### 12.1. When Public API Directly Uses Types from Another Module

Suppose a façade declares:

```java
package com.example.api;

import com.example.types.Widget;

public interface WidgetFactory {
    Widget create(String label);
}
```

If `com.example.api` defines a public method returning `Widget` from `com.example.types`, consumers reading that API typically need `Widget` to compile or use the public signature. Here:

```java
module com.example.api {
    requires transitive com.example.types;
    exports com.example.api;
}
```

is a natural design. A consumer:

```java
module com.example.app {
    requires com.example.api;
}
```

reads `com.example.types` per JPMS rules, and `import module com.example.api;` also exposes transitively exported simple names on demand.

### 12.2. When a Dependency Is Purely an Implementation Detail

If the service module uses `com.example.hidden.HiddenService` only inside a method body, with no public API signature or contract depending on that module's types, then normally:

```java
module com.example.api {
    requires com.example.hidden;
    exports com.example.api;
}
```

is the tighter, cleaner boundary. **Do not make `hidden` transitive** just so consumers get extra simple names; doing so widens API surface area, increases name collisions, and expands compatibility obligations.

**Practical rule:** inspect public/protected API signatures, generic types, thrown types, records, and public-visibility annotations to decide which modules are **public dependencies**. If a module is used only internally to parse config, log internally, or manage a cache, plain `requires` is usually better.

### 12.3. Compatibility When Changing a Module Descriptor

| Change | Potential Impact |
|---|---|
| `requires` → `requires transitive` | Expands consumer readability; `import module façade` pulls in more simple names, risking ambiguity |
| `requires transitive` → `requires` | Consumers lose indirect readability; sources relying on broad imports may fail to compile |
| Remove `exports p;` | Types in `p` become inaccessible to external named modules; likely a breaking change |
| `exports p;` → `exports p to A;` | Consumers other than A lose access |
| Add a new `requires transitive X` | Set of on-demand imported types grows, potentially introducing new name collisions |
| JDK upgrade alters `java.se` graph | `import module java.se` may import more types (JDK 24+ added transitive `java.base`) |
| Upgrade from JDK 23 preview to JDK 25 final | Must rebuild from source; verify syntax/precedence and all dependencies/agents |

Thus the exact same `import module M;` can yield **different sets of imported types when M's module descriptor changes**. This is the trade-off between concise code and implicit exposure to dependency versions. In public libraries, prefer explicit imports for collision-prone names or stability-critical APIs.

## 13. Maven, Gradle, IDEs, and Runtime Images

### 13.1. Compiler/Toolchain Is a Prerequisite

| Environment | What to Verify |
|---|---|
| Terminal | `java --version`, `javac --version`, exact JDK on PATH |
| IntelliJ/Eclipse/VS Code | Project SDK/compiler JDK, JDK 23 preview flags, module path, IDE build engine |
| Maven | Maven process JVM may differ from **Compiler JDK Toolchain**; pass `--enable-preview` to compiler/tests when targeting 23 |
| Gradle | Gradle daemon may run a different JDK than Java toolchain; set `options.compilerArgs`/task JVM flags properly in lab 23 |
| Production JDK 25+ | Use a release supporting finalized module imports; drop preview flags used solely for module imports |
| `jlink` image | Required modules actually exist in custom image; verify exports/readability and runtime dependencies |

Conceptual Maven compiler configuration for a **Java 23 lab** (not a complete POM):

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
</properties>
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version><!-- Use version approved by your organization --></version>
            <configuration>
                <release>23</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**This is a schematic rather than a runnable POM** because `<version>` is a placeholder. The key point is selecting an actual JDK 23 compiler and enabling preview at **compile, test, and run** when source uses preview module imports. When upgrading to JDK 25+, remove preview settings specific to module imports and compile for the newer release.

With a Gradle Java project (Kotlin DSL) using a Java 23 toolchain in a lab:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(23))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}
```

This is a **configuration snippet for a project with the Java plugin already applied**; it does not configure test engines/dependencies, module source paths, or `mainModule`. In real multi-module JPMS builds, plugins must accurately forward `--module-path`, `--module-source-path`, test module flags, and dependencies. Never treat a passing compiler build as proof that every test JVM has preview enabled.

### 13.2. Do Not Confuse a Java Module with a Maven/Gradle Module

- A **JPMS module** has a `module-info.java` descriptor and `requires transitive`.
- A **Maven module** is typically a sub-artifact in a multi-module reactor and does not inherently map to a JPMS module.
- A **Gradle subproject** is a build unit; it neither creates nor edits `module-info.java`.
- A JAR on the classpath belongs to the unnamed module, while a JAR on the module path is a named or automatic module depending on its metadata.
- A Maven/Gradle dependency does not automatically become `requires transitive` in a Java module descriptor.

If a dependency tree lists `com.example.hidden` as a Maven transitive dependency, "transitive" in Maven **does not mean the same thing** as Java's `requires transitive` keyword. The Java compiler follows **JPMS descriptors and readability**, never inferring module-import rules from Maven's dependency graph.

### 13.3. Runtime Images and Module Resolution

A custom `jlink` runtime contains only the linked modules. If source uses `import module java.sql;` while the deployed image lacks `java.sql`/`java.xml`/`java.logging`, the program cannot run normally just by adding more imports. When upgrading the JDK or relinking an image:

1. Verify `java --list-modules` inside the actual **`image/bin/java`**.
2. Ensure named modules and required transitive modules resolve cleanly.
3. Test behavior of actual API calls: DB drivers, XML parsers, logger/security providers.
4. Do not assume compiler imports mean runtime features are initialized.
5. Record the JDK vendor/full build and image digest; update and relink images on patches.

## 14. Diagnosing Common Errors

| Symptom | Likely Cause | Correct Resolution |
|---|---|---|
| `'module' is a preview feature and is disabled by default` on JDK 23 | Missing `--enable-preview --release 23` | Enable preview in JDK 23 compiler, test JVM, and JDK 23 runtime |
| `preview features are only supported for release 23` | Compiler release mismatches `--release` or wrong flags | Check `javac --version`; align compiler target and feature release under preview |
| `module com.example.api not found` | Module path/source path missing output or descriptor | Check `--module-source-path`, module output, `-m`/`-p` |
| `package ... is not visible` | Module not readable or package unexported | Fix `requires`/`exports`; do not use import to bypass JPMS |
| `cannot find symbol: Widget` after changing transitive | Changed `requires transitive types` to plain `requires types` | Restore transitive if part of public contract, or let app require/import directly |
| `HiddenService` has no simple name | Plain `requires hidden` does not propagate from façade | App declares `requires` and `import` for `hidden` if intended |
| `List is ambiguous` | Both `java.util.List` and `java.awt.List` imported on demand | Add `import java.util.List;`, use FQCN, or narrow imports |
| Type in `exports p to A` invisible in B | Qualified export excludes B | Check current named module name and descriptor |
| Package only `opens` | Reflection allowed, yet source cannot reference types | Needs `exports` for compile-time API; do not use `opens` as a fix |
| `import module java.se` misses `java.util.List` on JDK 23 | Prior to JDK 24, `java.se` lacked `requires transitive java.base` | Use `import module java.base;` or explicit imports; retest on JDK 24+ |
| `module java.se not found/not read` in unnamed module | `java.se` not a resolved root or absent from runtime | Pass `--add-modules java.se` if present; check JDK image |
| Preview class file `67.65535` fails to load on JDK 25 | Preview bytecode bound to JDK 23 | Recompile source on JDK 25+ without preview for module imports |
| Compiles on classpath, fails on module path | Named module enforces stricter readability/exports | Check `module-info.java` and module path; do not infer from classpath |
| Upgrading a library suddenly causes ambiguity | Module import picks up newly exposed indirect exports after descriptor change | Use single-type imports/FQCNs and source compatibility tests |
| Static helper method not found | Module import covers only top-level types | Use `import static` or qualify with class name |
| `--add-modules` works only when module exists | If module is missing from image, flag cannot create it | Rebuild runtime image with required module |

**Do not fix visibility errors by sprinkling `--add-opens` arbitrarily**, because `--add-opens` is for reflective access and does not make `import module` access unexported packages. `--add-exports` options are heavy-handed encapsulation overrides and should not replace proper export design permanently.

## 15. Self-Assessment Exercises (with Answers)

### Exercise 1 — Inspect the Graph and Compute the Import Set

Suppose M0 reads M1; M1 `exports p1; requires transitive M4; requires M5;`; M4 `exports p4;`; M5 `exports p5;`. When M0 uses `import module M1;`, which packages are imported?

**Answer:** `p1` and `p4`, not `p5`. M5 is only plain-required by M1, so readability does not propagate from M1 to M0.

### Exercise 2 — Qualified Export

M1 also has `exports p2 to M0; exports p3 to M3;`. M0 imports M1; what happens with `p2` and `p3`?

**Answer:** `p2` is imported because it is exported specifically to M0; `p3` is not imported because it is exported only to M3. Both require accessible public top-level types.

### Exercise 3 — Adding Direct `requires`

M0 adds `requires M5;` itself. With only `import module M1;`, is `p5` auto-imported?

**Answer:** **Not auto-imported** from M1. M0 reads M5 via its own `requires`, yet using simple names from `p5` requires `import module M5;`, `import p5.Type;`, or an appropriate package import.

### Exercise 4 — Two Kinds of "Transitive"

A Maven POM pulls in `lib-B` as a transitive dependency. Does that make `import module lib-A;` auto-import types from `lib-B`?

**Answer:** You cannot deduce that. You need named JPMS modules, `module-info.java`, `requires transitive lib-B`, and matching `exports`/readability/accessibility. Maven dependency resolution does not alter Java compiler rules.

### Exercise 5 — Java SQL and Indirect Exports

Why does `import module java.sql;` allow using `Logger` and `XPath`? Which modules do they belong to?

**Answer:** `java.sql` `requires transitive` `java.logging` and `java.xml`. `Logger` is exported by `java.logging`; `XPath` is exported by `java.xml`.

### Exercise 6 — Package Boundary

A module `requires transitive lib.internal`, and `lib.internal` only declares `opens p;`. Can `p.Secret` be imported by simple name from the façade?

**Answer:** **No**, because the package is unexported and types must be public/accessible; `opens` serves reflection and does not replace `exports`.

### Exercise 7 — Name Collision

Source has `import module java.base; import module java.desktop; List<?> xs;`. Why won't it compile, and how do you fix it?

**Answer:** `java.util.List` and `java.awt.List` share the same name. Add `import java.util.List;` or write `java.util.List<?> xs;`, and consider removing broad module imports.

### Exercise 8 — `java.se` Aggregator Across Versions

On JDK 23, you use `import module java.se;` yet `List` is not imported as expected. Why does Java 25+ behave differently?

**Answer:** From JDK 24 onward, `java.se` `requires transitive java.base`, whereas JDK 23 lacked that edge; JDK 23 needs a separate `java.base` import and `--add-modules java.se` if the aggregator isn't resolved. JDK 25 finalized module imports.

### Exercise 9 — Preview and Migration

A JDK 23 lab compiles with `--enable-preview --release 23`. Can the resulting `67.65535` file run on JVM 27 merely with `--enable-preview`?

**Answer:** **No**. Preview class files are tied to their exact JDK release; recompile from source on JDK 27 (where module imports are final), pick the Java target, and run tests.

### Exercise 10 — Changing a Public API Contract

Why does a library exposing public method `Widget create()` typically use `requires transitive com.example.types;` rather than plain `requires`?

**Answer:** Type `Widget` appears in the public API signature; consumers must read the module defining that type. `requires transitive` reflects that public dependency and allows `import module façade` to bring in the needed type.

### Exercise 11 — Does Module Import Open Internal Packages?

M1 `requires transitive` M4, yet M4 contains package-private `internal.impl.Hidden` and does not export `internal.impl`. Does `import module M1;` make `Hidden` visible?

**Answer:** No. Readability, exports, and public top-level access are independent requirements.

### Exercise 12 — Writing Another Negative Test

Starting from Section 6's lab, break access to `Widget` in two distinct ways, then restore it.

**Answer:** (1) change `requires transitive com.example.types` to `requires com.example.types`; (2) remove `exports com.example.types;` from the `types` module descriptor. Both break `Widget` access from `app` for different reasons.

## 16. Checklist When Adopting Module Imports in a Project

- [ ] Understand that `requires transitive` has been stable since Java 9; `import module` was preview in JDK 23/24 and **final in JDK 25**.
- [ ] Recognize module import as an **on-demand type import**, not `requires` or a classpath extension.
- [ ] Document the current module, imported module, and actual resolved module graph.
- [ ] Check directly exported packages and qualified exports targeting the **exact current module**.
- [ ] Follow **transitive dependencies** without confusing them with plain `requires`.
- [ ] Do not expect a module separately `requires`-ed by the app to be imported through an unrelated façade module import.
- [ ] Treat only accessible **public top-level types** as import candidates.
- [ ] Know that `opens` does not replace `exports` and FQCNs do not bypass JPMS.
- [ ] Know that `java.sql` transitively exposes `java.logging`, `java.transaction.xa`, and `java.xml`.
- [ ] Do not apply the post-JDK 24 `java.se` model when describing JDK 23's `java.se`.
- [ ] Distinguish compiler/module readability from Maven/Gradle dependency transitivity.
- [ ] Check simple-name collisions and use single-type imports where needed.
- [ ] Test both named and unnamed modules if the project supports both.
- [ ] Ensure JDK 23 preview sources use `--enable-preview --release 23` at compile time and preview at runtime.
- [ ] Port/recompile when moving to JDK 25+, dropping preview flags used solely for module imports.
- [ ] Audit APIs exposed by the module graph before switching `requires` ↔ `requires transitive`.
- [ ] Test builds, runtime images, dependencies, and CI on a real vendor-supported JDK.
- [ ] Have a rollback plan when changing module descriptors, public exports, or upgrading JDKs.

## 17. Official Sources and Currently Valid Documentation

1. [Oracle JDK23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html) — preview syntax, imported types, and `java.sql` example.
2. [Oracle JDK23 — JLS Addendum, Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/23/docs/specs/module-import-declarations-jls.html) — **§7.5.5**, standard M0/M1/M4/M5 example, qualified exports, and ambiguous import errors.
3. [OpenJDK — JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476) — Java 23 preview and design goals.
4. [OpenJDK — JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — JDK 24 updates to type-on-demand precedence and `java.se requires transitive java.base`.
5. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — finalized in JDK 25.
6. [Oracle JDK26 — Module Import Declarations](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html) — current guide on imported types, `java.sql`, `java.se`, and name ambiguity.
7. [Oracle JDK26 — Java Language Specification §7.5.5](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html#jls-7.5.5) — import definition in the current Java language.
8. [Oracle JDK23 — Module `java.sql`](https://docs.oracle.com/en/java/javase/23/docs/api/java.sql/module-summary.html) — direct/indirect exported packages and `requires transitive` to logging/XA/XML.
9. [Oracle JDK23 — Package `java.lang.module`](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/module/package-summary.html) — module resolution, root modules, and transitive dependencies.
10. [Oracle JDK23 — Preview Language Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html) — proper JDK 23 flags and preview binary limits.
11. [Oracle JDK23 — `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `--enable-preview`, module compilation.
12. [Oracle JDK23 — `java` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — `--module-path`, `--show-module-resolution`, `--describe-module`.
13. [Oracle JDK24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — specifically the `java.se` transitive change to `java.base`.
14. [Oracle JDK27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — confirms 23/24 preview status and JDK 25 final status in later releases.
15. [Oracle JDK25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — JEP 511 finalization milestone and differences from JEP 494.

**Conclusion:** `import module M;` takes **public top-level types** from **M's exported packages** and from **modules read because M `requires transitive` them**, **not** from plain `requires` edges. `requires transitive` governs readability propagation; `exports` governs accessibility; `import module` governs which simple names enter lookup scope. All three mechanisms must align **simultaneously**, and Java 23 preview status must be kept separate from the standardized Java 25+ API.
