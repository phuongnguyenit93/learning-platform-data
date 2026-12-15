# Syntax of `import module` and Scope of Imported Names

> **Chapter: Import module — Java 23.** **Module Import Declarations** allow writing `import module M;` to bring **accessible public types** from packages exported by module `M` (and certain **transitive** dependency modules) into the **name-lookup scope of that specific compilation unit**. The feature began in **JDK 23 via JEP 476 (first preview)**, continued in **JDK 24 via JEP 494 (second preview)**, and **became official in JDK 25 via JEP 511**. This lesson uses Java 23 to explain its origin, while current implementation targets **JDK 25 LTS or maintained JDKs with the finalized language API**; do not copy Java 23 preview flags into new production builds. This document references the **Java Language Specification (JLS) §7.5.5, §6.3, §6.4** and Oracle JDK 25 documentation.

## 1. Objectives and Completion Criteria

After this lesson, learners will:

1. Write valid **`import module M;`**, understanding when it applies on JDK 23 (preview) versus JDK 25+ (final).
2. Distinguish **module name**, **package name**, **type name**, and **static member**.
3. Accurately determine the **set of imported types**: **public top-level classes/interfaces** in packages **exported to the module being compiled**, plus packages exported by **modules read via transitive relationships through M**.
4. Understand that **on-demand import** does not mean every class is eagerly loaded or that all names are conflict-free.
5. Grasp **scope**: a single compilation unit, including valid type/module declarations and annotations, **without leaking into other Java files**.
6. Predict **shadowing/ambiguity** behavior when combining `import module` with `import java.util.List;` or `import java.util.*;` on JDK 25.
7. Distinguish `import module` from **`requires`, `requires transitive`, `exports`, `opens`, and `--add-modules`**.
8. Write three examples covering **java.base, java.sql, and java.se**, along with negative tests for scope, visibility, and module resolution.
9. Evaluate readability benefits, name-collision risks, when to retain explicit imports, and how to verify them in CI.

### Acceptance Criteria

| Test Item | Required Outcome |
| --- | --- |
| **Syntax** | `import module java.base;` compiles on **JDK 25+ without preview flags** |
| **Name set** | `List`, `Map`, `Stream` across multiple packages in `java.base` can use simple names |
| **Visibility limits** | Internal/non-exported types **do not automatically become accessible** |
| **Scope** | An import in `A.java` does not grant simple-name access in `B.java` |
| **Collision** | `java.awt.List` and `java.util.List` cause ambiguity if both are imported on demand |
| **Resolution** | Single-type import or appropriate package import resolves ambiguity on JDK 25 |
| **Transitive** | `import module java.sql;` brings exported types from `java.logging`/`java.xml` into scope |
| **Module resolution** | `java.se` must be in the resolved/readable module graph; on classpath, usually via `--add-modules java.se` |
| **Versioning** | Java 23 preview differs from JDK 25 final; JDK 23 preview artifacts are not used directly on newer JDKs |

## 2. Reviewing Java Imports Before Module Imports

Standard Java traditionally had the following import forms:

```java
import java.util.List;            // single-type import
import java.util.*;               // type-import-on-demand: 1 package
import static java.lang.Math.PI;  // single-static import
import static java.lang.Math.*;   // static-import-on-demand
```

For instance, a pipeline using `List`, `Stream`, `Function`, and `Collectors` normally required multiple imports:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class OldStyleImports {
    public static void main(String[] args) {
        List<String> words = List.of("lan", "minh", "lan");
        var counts = words.stream().collect(
                Collectors.groupingBy(Function.identity(),
                        Collectors.counting()));
        System.out.println(counts);
    }
}
```

Replacing these with `import java.util.*;` **is not enough**, because `java.util.function` and `java.util.stream` are **separate packages**, not child types imported automatically from the parent package.

**From JDK 25 onward**, the whole group can be shortened to:

```java
import module java.base;

public class ModuleImports25 {
    public static void main(String[] args) {
        List<String> words = List.of("lan", "minh", "lan");
        var counts = words.stream().collect(
                Collectors.groupingBy(Function.identity(),
                        Collectors.counting()));
        System.out.println(counts);
    }
}
```

Here, `List` belongs to `java.util`, `Function` to `java.util.function`, and `Collectors` to `java.util.stream`; all of these packages are **exported by `java.base`**. Hence one module import makes their public names searchable without listing each package.

**Do not mistake the scope:** `import module java.base;` **does not turn every module in the JDK into `java.base`**; it is bounded by that module's package exports and transitively readable dependencies. Expanding to `java.desktop` or `java.sql` is a separate step.

## 3. Standard Syntax and Valid Positions in Source

Per **JLS §7.5.5**, the grammar of a single-module-import declaration is:

```text
SingleModuleImportDeclaration:
    import module ModuleName ;
```

Examples:

```java
import module java.base;
import module java.sql;
```

### 3.1. Where Should It Be Placed?

In an **ordinary compilation unit**:

```java
package org.example.orders;

import module java.base;
import java.sql.Connection;

public final class OrderQuery {
    public Map<String, Integer> totals() {
        return Map.of("accepted", 3, "rejected", 1);
    }

    public Connection connectionExample() {
        return null; // illustrates the type in the API only
    }
}
```

- The `package` declaration (if present) precedes the imports section.
- `import` declarations precede class/interface declarations.
- `import module` **can be mixed** with single-type, package-on-demand, and static imports when needed.
- It can be used in **compact compilation units** (finalized in JDK 25) and **modular compilation units / `module-info.java`** per JLS rules, not only in classpath applications.
- Importing the same module **twice in the same file** is redundant; the JLS treats duplicate declarations as a single import, though duplicates should be avoided in code style.

### 3.2. Invalid Syntax Examples

| Statement | Problem |
| --- | --- |
| `import java.base;` | Not a module import; parsed as importing a nonexistent type `java.base` |
| `import module java.util;` | `java.util` is a **package**, not a module name |
| `import module java.base.*;` | Module imports **have no `.*`** |
| `import static module java.base;` | No static-module-import exists |
| `import module "java.base";` | Module name is not a string literal |
| `import module nonexistent;` | Module not found/readable; compiler error |
| `import module java.base` | Missing terminating semicolon |
| Writing `import module` inside a method body | Imports are top-of-compilation-unit declarations, not statements |

**You do not need `module-info.java` just to use `import module java.base;`** in a classpath application. However, when a project is a **named module**, *readability* rules and the JPMS module graph still apply.

## 4. Status Across Versions: Learn Java 23, Write Modern Code

| Java Release | JEP | Module Import Status | Appropriate Usage |
| --- | --- | --- | --- |
| **JDK 23** | **JEP 476** | **First preview** | Reproduce only in labs with `--enable-preview`; not recommended for production |
| **JDK 24** | **JEP 494** | **Second preview** | Shadowing and `java.se`/`java.base` rules updated; still preview |
| **JDK 25 LTS** | **JEP 511** | **Final / permanent** | Use per **JLS SE 25 §7.5.5**, no preview needed |
| **JDK 26/27** | Continues as Java language feature | **Remains final** | Compile for target release and verify compiler toolchain |

### Commands for Practice on a Modern JDK (Recommended)

```sh
java --version
javac --version

# Use JDK 25 (or newer supporting --release 25).
javac --release 25 ModuleImports25.java
java ModuleImports25
```

**Do not enable `--enable-preview`** for finalized module imports on JDK 25+. If using a JDK 27 compiler targeting `--release 25`, confirm the compiler supports that release and compatible API/library dependencies.

### Historical Commands to Reproduce JDK 23 (Not Recommended for Production)

```sh
# Only on JDK 23 installed and set up for a lab.
javac --enable-preview --release 23 ModuleImports25.java
java --enable-preview ModuleImports25
```

The `ModuleImports25.java` example above uses only `import module java.base;` and already-stable APIs, so it illustrates JEP 476's idea on JDK 23. Still, **do not carry JDK 23 preview class files to a JDK 25/27 JVM**; each preview round has a contract tied to its release.

### Why Does JEP 494 Matter?

The **second preview in JDK 24** did more than change a JEP number: it adjusted the rule so **type-import-on-demand declarations can shadow names from module imports**, and made **`java.se` `requires transitive java.base`** (as well as permitting transitive dependencies on `java.base`). Thus importing `java.se` brings the **entire Java SE API** into scope according to the module graph. **Do not back-project this behavior verbatim onto Java 23's first preview.**


## 5. Which Exact Names Are Imported?

According to **JLS SE 25 §7.5.5**, an `import module M;` declaration brings into **on-demand name lookup** the **public top-level classes/interfaces** belonging to:

1. **Packages exported by module M to the module being compiled**, and
2. **Packages exported to the current module by modules that the current module reads *by reading M***—that is, `requires transitive` edges in the module graph, potentially across multiple hops.

These conditions are evaluated **at compile time**. They are affected by **module readability**, **qualified exports**, and module versions on the module path or runtime image.

### 5.1. Three Filter Layers Before a Name Is Available

```mermaid
flowchart TD
    A["import module M;"] --> B{"Is module M resolved and readable?"}
    B -->|No| X["Compile-time error"]
    B -->|Yes| C["Packages M exports to current module"]
    B -->|Yes| D["Packages from transitively readable modules via M"]
    C --> E["Only accessible public top-level types"]
    D --> E
    E --> F["On-demand simple names in compilation unit"]
    F --> G{"Collision or shadowing?"}
    G -->|No| H["Simple name resolves"]
    G -->|Yes| I["Add explicit/package import or fully-qualified name"]
```

| Case Inside the Imported Module | Enters Simple-Name Scope? | Why |
| --- | --- | --- |
| `public class Service` in `exports api;` | **Yes**, if module is readable | Exported package, public top-level |
| `interface Contract` (public) in `exports api;` | **Yes** | Public top-level interface |
| `package-private class Internal` in `exports api;` | **No** | Not an accessible public top-level type |
| `public class Hidden` in a **non-exported** package | **No** | JPMS encapsulation |
| `public class Restricted` in `exports p to another.module;` | **No** if current module is not listed | Qualified exports |
| `public class FromTransitive` in module N via `M requires transitive N` | **Yes**, if N exports the package to current module | Transitive readability |
| Type in N when M only has `requires N;` | **No *via importing M*** | No transitive readability through M |
| Nested type `Map.Entry` | Simple name `Entry` is not auto-imported | Module import covers public **top-level** types only |
| Static method `Math.max` or field `Math.PI` | **Not imported directly** | Not a static import |
| Resource file or ServiceLoader provider | **Not added to Java names** | Not a Java type import |

**Precisely stated:** module import imports **type lookup by simple name**; it does not "import a whole package into a variable", does not "import private APIs", and **does not load every class into the JVM at startup**.

### 5.2. Public Does Not Mean Accessible

A class declared `public` can still reside in a package that the module **does not export**. In that case, consumers in other modules cannot use that class merely because they know the module name.

Example of a hypothetical module:

```java
module com.example.engine {
    exports com.example.engine.api;
    // Does not export com.example.engine.internal
}
```

If `com.example.engine.api.Service` is public, it enters scope when a consumer reads the module and uses `import module com.example.engine;`. By contrast, `com.example.engine.internal.SecretUtil` is **neither** imported by simple name **nor** valid API when referenced by full name from a consumer module.

**`opens` is not `exports`**: a package that is only `opens` for deep reflection **does not thereby become an exported package for module import**. Do not use `--add-opens` to fix compile errors from missing public exports; inspect the module/API design instead.

### 5.3. Qualified Exports Depend on Who Is Importing

Example:

```java
module com.example.lib {
    exports com.example.publicapi;
    exports com.example.partnerapi to com.example.partner;
}
```

Module `com.example.partner` is allowed to see public types in both packages (if it reads `com.example.lib`). Any other consumer module sees only types in `com.example.publicapi`. **The exact same `import module com.example.lib;` statement can expose different sets of available names** depending on the current module and module graph.

You cannot bypass this with `import module com.example.lib;` or `import com.example.partnerapi.Type;`: JPMS access checks remain enforced.

### 5.4. Public Top-Level Types vs Nested Member Types

Example:

```java
import module java.base;

public class EntryDemo25 {
    public static void main(String[] args) {
        Map<String, Integer> map = Map.of("a", 1);
        Map.Entry<String, Integer> first = map.entrySet().iterator().next();
        System.out.println(first.getKey() + "=" + first.getValue());
    }
}
```

`Map` is a **public top-level type** because `java.util` is exported. `Map.Entry` is a **nested interface** of `Map`, usable via the qualified name `Map.Entry` once `Map` is in scope. **Do not conclude `Entry` is imported on its own via `import module java.base;`**; if you want the simple name `Entry`, add a matching single-type import `import java.util.Map.Entry;`.

## 6. Transitive Relationships: Which APIs Does Reading a Module Pull In?

### 6.1. Current Example: `import module java.sql;`

On Java 25, module `java.sql` exports database APIs and declares **transitive dependencies** on modules such as `java.logging` and `java.xml`.

Thus:

```java
import module java.sql;

public class SqlScope25 {
    public static void main(String[] args) throws Exception {
        // java.sql:
        Connection unusedConnection = null;

        // java.logging via transitive readability:
        Logger logger = Logger.getLogger("module-import-demo");

        // java.xml via transitive readability:
        XPath xpath = XPathFactory.newInstance().newXPath();

        logger.info("Connection=" + unusedConnection
                + ", XPath=" + xpath.getClass().getSimpleName());
    }
}
```

```sh
# Use JDK 25+ (no preview).
javac --release 25 SqlScope25.java
java SqlScope25
```

**Expected:** the source compiles, and `Logger` and `XPath` resolve without writing separate `import java.util.logging.Logger;` or `import javax.xml.xpath.XPath;` statements. No real database connection is made, and the program **needs no JDBC driver** for this example.

**Do not overgeneralize:** `import module java.sql;` does not automatically import arbitrary modules just because they exist in the runtime image. Only eligible exported types from the imported module and **transitive dependencies read via that module** enter scope under the JLS.

### 6.2. Hypothetical Diagram: `exports` + `requires transitive`

Suppose:

```java
module m.app {
    requires m.facade;
}

module m.facade {
    exports facade.api;
    exports facade.partner to m.app;
    requires transitive m.contract;
    requires m.helper;
}

module m.contract {
    exports contract.api;
}

module m.helper {
    exports helper.api;
}
```

The module declarations above are **illustrative models**—do not place multiple `module` declarations inside a single real `module-info.java`. For a source file in `m.app`:

```java
import module m.facade;

class Demo {
    FacadeService service;   // facade.api.FacadeService if public
    ContractType contract;   // contract.api.ContractType if public
}
```

| Package | Imported via `import module m.facade`? | Reason |
| --- | --- | --- |
| `facade.api` | Yes | Publicly exported from m.facade |
| `facade.partner` | Yes **inside m.app** | Qualified export to m.app |
| `contract.api` | Yes | m.facade `requires transitive m.contract` |
| `helper.api` | **Not via that import** | m.facade only `requires m.helper`, not transitive |
| Unexported internal package | No | Access restriction |

**Takeaway from the example:** `import module M` is not equivalent to "scoop up every module sitting behind M". The reach of `requires transitive` must be read from **module descriptors and the readability graph**, not guessed from names.

### 6.3. `java.se`: Aggregator Module and Java 24 Changes

`java.se` is an **aggregator module**: it **exports no packages itself**, yet holds `requires transitive` declarations to the other Java SE modules.

- In **JDK 23 first preview**, you could not assume `import module java.se;` included the entire `java.base` API under the newer semantics.
- **JDK 24/JEP 494** allowed transitive dependencies on `java.base`, and `java.se` gained `requires transitive java.base`.
- From **JDK 25 final/JEP 511**, `import module java.se;` can bring **all Java SE exported APIs** into scope (when the module is readable/resolved), including `java.base`.

JDK 25 example:

```java
import module java.se;

public class JavaSeScope25 {
    public static void main(String[] args) {
        List<String> values = List.of("a", "b"); // java.base
        XPath xpath = XPathFactory.newInstance().newXPath(); // java.xml
        System.out.println(values.size()
                + ": " + xpath.getClass().getSimpleName());
    }
}
```

For **classpath/unnamed module** applications, `java.se` **is not in the default set of root modules**; ensure it is resolved:

```sh
javac --release 25 --add-modules java.se JavaSeScope25.java
java --add-modules java.se JavaSeScope25
```

If using a **named module**, declare the appropriate dependency in `module-info.java` rather than throwing in flags arbitrarily. **Do not equate "Java SE API" with every module prefixed `jdk.*`**: JDK-specific tools and internal modules do not become public Java SE API through `java.se`.

**Avoid using `import module java.se;` in every file** when only a couple of types are needed. Overly broad scope increases **simple-name collisions** and obscures dependencies.

## 7. Scope: One Compilation Unit, Not the Whole Package

An **import declaration** makes type names usable as **simple names** within **the exact compilation unit containing the import**. It is not project-wide or module-wide, does not carry over to other source files in the same package, and does not "change the current package".

### 7.1. Scope Illustrated with Two Source Files

File `A.java`:

```java
import module java.base;

class A {
    List<String> values() {
        return List.of("a");
    }
}
```

File `B.java` **without an import declaration**:

```java
class B {
    // Compile error: List is not in java.lang
    List<String> values = List.of("b");
}
```

Run:

```sh
javac --release 25 A.java B.java
```

**Expected:** `A.java` resolves `List`; `B.java` fails because `List` cannot be found. Compiling in the same command, directory, or package **does not share import declarations**.

Fix `B.java` to:

```java
import java.util.List;

class B {
    List<String> values = List.of("b");
}
```

Now both files independently have the names they need. **Prefer explicit type imports** in files with few dependencies or when code is read across multiple teams.

### 7.2. Scope Across Declarations and Annotations

Per **JLS §6.3**, type names imported by a module import are in scope throughout:

- **Class/interface declarations** of the current compilation unit.
- The **module declaration** if the import sits in a modular compilation unit.
- Certain **annotations applied to the module or package declaration** of the same compilation unit.

Scope **excludes** other compilation units, **expressions inside other import declarations**, and the **package declaration** itself (except annotations on that package declaration per JLS rules).

### 7.3. Import Is Not a Runtime Statement

```java
import module java.base;

public class ScopeDemo25 {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3);
        System.out.println(values.size());
    }
}
```

`import module` is processed at **compile time**; it **does not** execute before `main`, invoke a module initializer, allocate `List`, create objects, or trigger class loading merely because names are imported.

All access checks, class loading, JCA providers, `ServiceLoader`, and native libraries remain governed by runtime and the actual module graph.


## 8. Name Collisions, Ambiguity, Shadowing: Crucial Rules for Correct Use

Because one `import module java.base;` statement brings **many public names** into scope, collision risk rises when multiple modules are combined.

### 8.1. Two Modules Both Defining `List`

Example that **intentionally fails to compile** on JDK 25:

```java
import module java.base;    // java.util.List
import module java.desktop; // java.awt.List

public class AmbiguousList25 {
    List<String> values = List.of("a"); // ERROR: List is ambiguous
}
```

**Cause:** `java.base` exports `java.util.List` (interface), and `java.desktop` exports `java.awt.List` (GUI class). Both public classes/interfaces share the **simple name `List`**. Module import is **on demand**; it will not arbitrarily pick one when a collision occurs.

**Note:** `java.lang.classfile.Label` (finalized in JDK 24) can also collide on the name `Label` with `java.awt.Label` when both `java.base` and `java.desktop` are imported. New collisions can appear when upgrading the JDK even if source code barely changes.

### 8.2. Fix 1: Explicit Single-Type Import

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedList25 {
    List<String> values = List.of("a");
    java.awt.List desktopList; // write full name if AWT type is also needed
}
```

**Expected:** `List` resolves to `java.util.List`. Explicit single-type imports **shadow** on-demand imported types sharing the same simple name.

This is the **least ambiguous** fix and holds up even across Java versions whose preview phases had slightly different shadowing rules.

### 8.3. Fix 2: Package-On-Demand Import in JDK 24+

```java
import module java.base;
import module java.desktop;
import java.util.*;

public class ResolvedWithPackage25 {
    List<String> values = List.of("a");
}
```

In **JDK 24 second preview and JDK 25 final**, **a type-import-on-demand `import java.util.*;` shadows names with the same simple name brought in by a module import**. Thus `List` from `java.util` takes precedence even though `java.awt.List` is also in module-import scope.

**Historical trap:** this piece of semantics changed in **JEP 494 in Java 24**. **Do not claim package-on-demand shadowing behaved identically in Java 23 first preview**; follow the JLS for the compiler you are running. For codebases wanting minimum surprises, explicit `import java.util.List;` remains the safest and easiest-to-review choice.

### 8.4. Fix 3: Fully Qualified Name

```java
import module java.base;
import module java.desktop;

public class ExplicitNames25 {
    java.util.List<String> values = java.util.List.of("a");
    java.awt.List guiList; // no instance created: safe in headless mode
}
```

This fits rare spots where **both colliding types** are needed in one file. Avoid writing full names for all types if it hurts readability.

### 8.5. Precedence Rules to Remember on JDK 25

| Situation | Result |
| --- | --- |
| Two `import module` statements supply the same simple name `List` from two packages | **Ambiguous** unless shadowed appropriately |
| Add `import java.util.List;` | **Single-type import** disambiguates `List` |
| Add `import java.util.*;` | **Type-import-on-demand shadows module import** (JDK 24+ semantics) |
| Add `import static SomeType.*;` exposing a nested type of the same name | **Static-import-on-demand** also has rules shadowing module import |
| A colliding type is declared in the package being compiled | JLS declaration/shadowing rules apply; module import is not arbitrarily preferred |
| Two **single-type imports** from different packages with the same simple name | Usually a **compile-time error right at the imports**, regardless of module import |
| Writing `import module java.base;` twice | Redundant; same effect as writing it once |
| Using full name `java.util.List` | Does not rely on simple-name lookup |
| An imported name never appears in code | No reason for the compiler to resolve it to a concrete class |

**Do not think module import changes a type's full name.** `java.util.List` is still `java.util.List`; module import only controls whether **`List`** can be written in the source file.

### 8.6. Shadowing Is Not a Security Boundary

Even when `import java.util.List;` shadows `java.awt.List` in simple-name lookup, **both remain accessible APIs** under the module graph when eligible. Shadowing **does not disable the other module**, hide the API at runtime, or enforce access permissions.

Similarly, `--add-exports` is a narrow way to **alter module-boundary access**, not a standard fix for simple-name ambiguity. In new code, fix imports and clarify module design instead.

## 9. How Does `import module` Differ from `requires` and `exports`?

This is the most common source of confusion when learning the Java module system (JPMS).

| Mechanism | Where Declared | Primary Effect | Brings Short Names into Scope? |
| --- | --- | --- | --- |
| `import module M;` | Top of source file / modular unit | Imports accessible public types from exports/transitive packages per JLS | **Yes, within the current file** |
| `requires M;` | `module-info.java` | Current module **reads** M (readability edge) | **No**; does not auto-import simple names into source |
| `requires transitive M;` | `module-info.java` | Current module reads M and forwards readability to client modules | **No**; does not auto-import simple names |
| `exports p;` | `module-info.java` | Exposes public types of package p to consumer modules | **No** auto-import in consumers |
| `exports p to A;` | `module-info.java` | Exports only to module A | No; still requires explicit import or full reference |
| `opens p;` | `module-info.java` | Grants deep reflection under JPMS | **No** compile-time import access |
| `--add-modules M` | Command line | Adds root module for resolution | Does not replace source import syntax |
| `--add-reads`/`--add-exports` | Command line (tool/runtime) | Temporary module-graph/access overrides | Not a standard API-design practice |
| `import p.Type;` | Top of Java file | Imports one canonical type | Yes, that type |
| `import p.*;` | Top of Java file | On-demand import from **one package** | Yes, matching types |

### 9.1. Valid Named-Module Example

Illustrative layout (the files below are **coding exercises**, not files to create inside STEP_4):

```text
src/
  example.report/
    module-info.java
    example/report/Report.java
```

File `src/example.report/module-info.java`:

```java
module example.report {
    requires java.sql;
}
```

File `src/example.report/example/report/Report.java`:

```java
package example.report;

import module java.sql;

public final class Report {
    public static void main(String[] args) {
        Driver driver = null;
        System.out.println("Uses type: " + Driver.class.getName());
    }
}
```

Build and run on **JDK 25**:

```sh
javac --release 25 --module-source-path src \
      -d out --module example.report

java --module-path out -m example.report/example.report.Report
```

**Explanation:**

- `requires java.sql;` creates the **readability edge** so module `example.report` can see `java.sql`.
- `import module java.sql;` lets `Report.java` write `Driver` instead of `java.sql.Driver`.
- `Driver.class.getName()` merely prints the class name; no JDBC driver provider or database connection is required.
- If you delete `requires java.sql;`, `import module java.sql;` **does not create a substitute dependency**. The compiler reports that the module is not read or the type is inaccessible.

### 9.2. Imports Can Also Appear in `module-info.java`

JLS SE 25 allows a **modular compilation unit** to have imports before the module declaration, for instance:

```java
import module java.sql;

module example.report {
    requires java.sql;
    uses Driver;
}
```

In this snippet, `Driver` in `uses Driver;` resolves to `java.sql.Driver` per import and readability rules. An equivalent style many projects prefer for clarity is:

```java
module example.report {
    requires java.sql;
    uses java.sql.Driver;
}
```

**Avoid using `import module` in `module-info.java` just to shorten one rare name** if the team isn't used to it. `requires` still serves its independent purpose; never remove it just because an import is present.

### 9.3. No Implicit Static Import

```java
import module java.base;

public class NoStaticImport25 {
    public static void main(String[] args) {
        double a = Math.max(2.0, 3.0);  // OK: type name Math is available
        double b = Math.PI;             // OK: static field through type name

        // max(2.0, 3.0);               // ERROR without static import
        System.out.println(a + b);
    }
}
```

To call `max(...)` or `PI` directly without `Math.`:

```java
import module java.base;
import static java.lang.Math.max;
import static java.lang.Math.PI;

public class WithStaticImport25 {
    public static void main(String[] args) {
        System.out.println(max(2.0, 3.0) + PI);
    }
}
```

**Conclusion:** module import does not import static methods or fields directly. Members are accessed via **`Type.member`** or a **separate static import**.

### 9.4. Importing Is Not `ServiceLoader` or a Module Image Builder

A service provider enters the resolved graph only when module resolution and packaging allow it; `import module M;` does not automatically `uses`/`provides` a service or add provider JARs.

To inspect the module graph of a runtime image, use the proper tools rather than inferring from source imports. `jlink` builds custom runtime images; module import is a **compile-time lookup mechanism**, not a replacement for `jlink --add-modules`.


## 10. Observing the Module Graph and Verifying Imported Names

There is no single command that prints "every simple name `import module M` brings into scope" universally for all source files. The result depends on the **compilation unit's module**, qualified exports, compiler release, and other imports/declarations. Still, you can combine these tools to investigate:

```sh
# List modules in the current JDK/runtime image.
java --list-modules

# Inspect the official descriptor of java.sql.
java --describe-module java.sql

# Inspect the descriptor of aggregator java.se.
java --describe-module java.se

# If a module is packaged in a modular JAR:
jar --describe-module --file libs/example-library.jar

# Analyze static module dependencies of an application JAR (substitute real file).
jdeps --print-module-deps app.jar
```

### 10.1. Read `requires transitive` Before Guessing About Imports

Descriptive output for `java.sql` might include:

```text
exports java.sql
exports javax.sql
requires transitive java.logging
requires transitive java.transaction.xa
requires transitive java.xml
```

These are **representative lines**, not the full fixed output of any single JDK build. The key question is: **can the source module read `java.sql`?** If so, public types in packages exported by `java.sql` and by modules read *via `java.sql`'s transitive dependencies* are candidates brought into simple-name lookup by the module import.

**Do not confuse modules present in the image with modules resolved and readable.** A module appearing in `java --list-modules` is not guaranteed to be in your application's module graph at compile or run time.

### 10.2. When the Compiler Errors, Request Verbose Diagnostics

```sh
javac --release 25 -Xdiags:verbose AmbiguousList25.java
```

**Expected:** the compiler identifies the colliding types and their originating packages. Read **both candidates** before fixing; do not randomly swap modules or toggle unrelated Javadoc/JVM flags.

### 10.3. Can Full Names Verify Access?

Yes—for instance, writing `java.util.List<String>` instead of `List<String>`. If the compiler reports it inaccessible even with the fully qualified name, the cause is **the module does not read the package's module, the package is unexported**, or the dependency is missing. Adding `import module M;` **is not** a way to grant access.

Conversely, if the **fully qualified name compiles** while the simple name fails to resolve, focus on **imports, scope, and shadowing**.

## 11. Choosing Appropriate Imports for Real Projects

Module import aims to **reduce boilerplate**, especially in learning code, API examples, or libraries with cleanly organized exports. Even so, **fewer import lines does not always mean easier comprehension**.

### 11.1. Decision Table

| Situation | Option to Consider | Why |
|---|---|---|
| One file uses many classes from `java.util`, `java.util.stream`, `java.util.function` | `import module java.base;` on JDK 25+ | Consolidates imports across multiple packages of one module |
| Uses only `List` and `Map` | `import java.util.List;` and `import java.util.Map;` | Dependencies are explicit, scope is narrow |
| Code uses SQL/JDBC + transitively exported logging + XML APIs | `import module java.sql;` | Cohesive API group, though transitive behavior still needs documenting |
| GUI + collections causing `List` ambiguity | Explicit `import java.util.List;` / `java.awt.List` | Does not rely on inference |
| Long-lived public API/library source | Intentional imports with consistent formatter/linter | Easier dependency review, reduces JDK-upgrade drift |
| Modular JPMS application | `requires` in `module-info.java` + per-file imports | Keeps readability and source lookup distinct |
| Source must compile with `--release 21`/`23` | Traditional package/type imports | Module import **is not a final language feature** in older releases |
| Small tutorial on Java 25+ | `import module java.base;` or compact source | Faster API onboarding, less boilerplate |
| App needing "all Java SE APIs" | `import module java.se;` + proper module resolution | Very broad scope; use only intentionally |
| Internal/non-exported APIs | **Do not** use module import as a bypass | JPMS encapsulation still holds |

### 11.2. Clear Trade-Offs

**Benefits:**

- Fewer import lines when one module holds many public packages.
- Highlights the **API group** an application relies on.
- Convenient for small examples/programs where dependencies are already obvious.
- Can leverage modules designed as **facades** using `requires transitive`.

**Costs / Risks:**

- Introduces many simple names into scope, increasing ambiguity when adding modules or upgrading the JDK.
- Harder for code reviewers to tell which package a type belongs to from imports alone.
- Qualified exports and transitive graphs can shift across module versions or contexts.
- Does not eliminate JPMS readability decisions; can cause confusion between `import` and `requires`.
- An import-on-demand for a name can **shadow** a name from another module under JDK 25 rules, making code semantics sensitive to import interactions.

**Recommendation:** in projects with strict coding standards, agree on **explicit imports for collision-prone simple names** like `List`, `Date`, and `Label`; use module imports where they genuinely improve clarity, not simply to type fewer characters.

### 11.3. Minimum Runtime and Recompilation

A source file using `import module java.base;` is finalized Java 25 source. Running:

```sh
# JDK 25 compiler; Java 25 language syntax cannot be used with target 21.
javac --release 21 ModuleImports25.java
```

**Expected: compile error** because module-import syntax does not exist in Java 21. **`--release` does more than change the bytecode major version**; it also restricts **language syntax and Java SE APIs** to the target release.

There are two approaches:

1. If Java 21 is still supported, **keep traditional imports** and exclude Java 25 language features from shared source.
2. If raising the minimum runtime to Java 25+, **update the compiler release target**, dependencies, CI, and documentation, and test on the actual target JDK.

**Do not invoke `javac --enable-preview --release 23` on a JDK 25 compiler** to build binaries for JVM 23. Preview applies only to the current compiler's release; there is no valid way to "backport" an old preview via that flag.

### 11.4. Binaries and Performance

`import module M;` changes **syntax and compile-time name resolution**; it is not a JEP that accelerates the JIT or adds JVM instructions. Given the same resolved types and methods, import style **is not a factor that speeds up an algorithm**.

There is, however, one source-compatibility risk: when upgrading the JDK or module APIs, **the set of exported public types can change**, introducing new simple-name ambiguities. Compile regression tests therefore remain important.

## 12. Test Matrix: Correct Name Scope and Correct Behavior

| Test ID | Test Case | Expected Result | Dimension |
| --- | --- | --- | --- |
| **SYN-01** | `import module java.base;` on JDK 25 | Compiles without preview flags | Syntax |
| **SYN-02** | `import module java.util;` | Compiler error because not a module | Syntax |
| **SYN-03** | `import module java.base.*;` | Compiler error | Syntax |
| **SYN-04** | Place import inside a method body | Compiler error | Grammar |
| **SYN-05** | Write the same module import twice | Semantically equivalent to once | Redundancy |
| **SCP-01** | File imports `java.base` and uses `List`, `Map`, `Stream` | Names resolve | Scope |
| **SCP-02** | `A.java` has import, `B.java` does not | `B` cannot use bare `List` | Scope |
| **SCP-03** | Use `Entry` alone for `Map.Entry` | No implicit nested-type import | Scope |
| **SCP-04** | Call `max(...)` without static import | Not resolved via module import | Scope |
| **EXP-01** | Public top-level type in exported package | Importable if readable | Export |
| **EXP-02** | Public type in non-exported package | Cannot be imported or qualified-accessed normally | Encapsulation |
| **EXP-03** | Export qualified to another module | Current consumer has no access | Export |
| **TRN-01** | `java.sql` brings `Logger` and `XPath` into scope | Compiles with valid JPMS graph | Transitive |
| **TRN-02** | Module has non-transitive `requires` to N | Types of N not imported via M | Transitive |
| **TRN-03** | `java.se` + `--add-modules java.se` (classpath) | Eligible Java SE names resolve | Resolution |
| **AMB-01** | `java.base` + `java.desktop` and `List` | Ambiguous compile error | Ambiguity |
| **AMB-02** | Add `import java.util.List;` | Resolves to `java.util.List` | Shadowing |
| **AMB-03** | Add `import java.util.*;` on JDK 25 | Package-on-demand shadows module import | Shadowing |
| **AMB-04** | Use full `java.awt.List` and `java.util.List` | Independent of simple-name lookup | Qualification |
| **JPMS-01** | Named module with `requires java.sql;` | `import module java.sql;` works | Readability |
| **JPMS-02** | Remove `requires java.sql;` from named module | Compilation fails | Readability |
| **JPMS-03** | Import in `module-info.java` with `uses Driver;` | Resolves `java.sql.Driver` if readable | Modular unit |
| **MIG-01** | Use `--release 21` with module import | Compiler rejects Java 25 source | Compatibility |
| **MIG-02** | Use `--release 25` on JDK 25/27 | Compiles normally without preview | Compatibility |
| **MIG-03** | Build JDK 23 preview, run on JDK 25 | Must not rely on old preview binaries | Compatibility |
| **OPS-01** | `java --describe-module java.sql` | Shows exports and transitive dependencies | Tooling |
| **OPS-02** | Upgrade JDK and recompile same source | No unreviewed new ambiguities | CI |

**Evaluating results:** an intentional compiler-error case is a **PASSing negative test if it fails for the expected reason**. Do not compile all failing snippets in one shared build and treat a CI failure as a broken product. Separate test cases and record expected exit codes.

### Structuring a CI Matrix

```text
job: jdk25-module-import
  compiler: JDK 25
  flags: --release 25
  expected: positive samples compile/run PASS

job: jdk27-module-import
  compiler: JDK 27
  flags: --release 27
  expected: no new ambiguity/regression

job: jdk21-minimum-runtime
  compiler: JDK 25
  flags: --release 21
  expected: traditional-import fallback PASS; module-import source FAIL

job: java23-historical-preview-lab (optional)
  compiler/runtime: JDK 23
  flags: --enable-preview --release 23 / --enable-preview
  expected: only JEP476 historical semantics, no production artifact
```

This is **pseudocode describing CI jobs**, not YAML for a specific CI platform. Define equivalent jobs in your build system, pin JDK/vendor/patch versions, and archive compiler diagnostics.

## 13. Common Error Scenarios

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| `class, interface, enum, or record expected` near `import module` | Import placed in wrong location | Move to top of compilation unit |
| `preview features are disabled by default` on JDK 23 | JEP 476 not yet final in 23 | Labs use `--enable-preview --release 23`; production uses JDK 25 |
| `--enable-preview` rejected with `--release 23` on JDK 25 | Preview flags cannot target a different release than the compiler | Recompile against finalized JDK 25 source/API |
| `reference to List is ambiguous` | Both `java.base` and `java.desktop` imported | Single-type import or FQN |
| Compiler picks name from `import java.util.*` over module import | JDK 24+ shadowing rules | Consult JLS §6.4.1 and clarify with explicit import |
| `module not found: java.se` or unreadable | Module not resolved/readable | On classpath try `--add-modules java.se`; in JPMS check `requires` |
| `package ... is not visible` | Missing readability or non-exported package | Check `module-info.java` and exports |
| `cannot find symbol` for public type in transitive module | Dependency is not `requires transitive` or qualified export excludes caller | Check `java --describe-module` and JLS |
| Nested interface `Entry` fails to resolve | Module import does not auto-import nested member types | Use `Map.Entry` or single-type import |
| Static `max()` fails to resolve | Module import is not a static import | `Math.max(...)` or `import static Math.max;` |
| Another file in the same package lacks `List` | Imports are not package-scoped | Add the import to each file |
| Runs on JDK 25, fails to compile under `--release 21` | Module import is a finalized Java 25 language feature | Use traditional imports or raise minimum runtime |
| `ClassNotFoundException` on startup | Runtime packaging/classloading issue | Check classpath/modulepath/image, not only imports |
| Library JAR changed qualified exports | Module API/visibility contract changed | Pin dependency, compile-test on target JDK |
| Many unused imports when using module import | Style/linter or IDE settings out of sync | Trim imports, configure Java 25-aware formatter/linter |
| IDE underlines module import in red while `javac` 25 passes | Outdated IDE parser/language level | Upgrade IDE/toolchain and project language settings |

### A Quick Diagnostic Workflow

1. Check **`javac --version`** and `--release`/`--enable-preview` flags.
2. Verify the name after `import module` is a **real module name** present on the module path or runtime.
3. For named modules, inspect **`requires`** and readability conditions.
4. Inspect the module descriptor for **`exports`, `exports ... to`, and `requires transitive`**.
5. For ambiguity, add an **explicit type import or fully qualified name**.
6. Retest on the target JDK; preserve compiler diagnostics and avoid unnecessary JPMS-bypass flags.


## 14. Practice Exercises with Solutions

### Exercise A — Replacing Multiple Package Imports with One Module Import

**Prompt:** use `List`, `Map`, `Stream`, and `Predicate` in JDK 25. Write two versions: explicit per-type imports and `import module java.base;`.

**Reference solution:**

```java
import module java.base;

public class Collections25 {
    public static void main(String[] args) {
        Predicate<String> longEnough = s -> s.length() >= 3;
        List<String> result = Stream.of("an", "binh", "lan")
                .filter(longEnough)
                .toList();
        Map<String, Integer> lengths = result.stream()
                .collect(Collectors.toMap(s -> s, String::length));
        System.out.println(lengths);
    }
}
```

```sh
javac --release 25 Collections25.java
java Collections25
```

**Expected:** prints a map containing two keys `binh` and `lan` with lengths `4` and `3` (map iteration order is not a contract; do not assert a fixed printed order). Switching the module import back to package imports must preserve the exact logic.

### Exercise B — Catching Scope Between Two Files

**Prompt:** create two classes in the same package where only one has `import module java.base;`; both reference `List`.

**Expected:** the file missing the import reports a compile error on `List`. Adding `import java.util.List;` to that file resolves it. **An import never applies to an entire package or compile invocation.**

### Exercise C — Triggering Controlled Ambiguity

**Prompt:** in one file, import `java.base` and `java.desktop`, then declare `List<String>`.

**Expected:** the compiler reports ambiguity between `java.util.List` and `java.awt.List`. Try three fixes: `import java.util.List;`, `import java.util.*;` (JDK 25), or a fully qualified name. Explain the **JDK 24+ package-on-demand shadows module import** rule.

### Exercise D — Checking Transitive Java SE APIs

**Prompt:** use `import module java.sql;`, and declare variables of type `Logger` and `XPath` without writing two explicit package imports.

**Expected:** JDK 25 compiles it because `java.sql` transitively reads `java.logging` and `java.xml`; no JDBC connection or database is needed.

### Exercise E — `java.se` Aggregator

**Prompt:** run `JavaSeScope25` on the classpath without `--add-modules java.se`, then add the option.

**Expected:** when `java.se` is not resolved/readable, the compiler reports the module is missing from the graph; when `--add-modules java.se` is added appropriately at compile and run time, the Java SE API types resolve. Remember this is a **module resolution property**, not the `import` statement enabling a module.

### Exercise F — Comparing `exports` and `opens`

**Prompt:** create two packages in a named module—one with `exports` and one with `opens` only. The consumer module declares `requires` and `import module`.

**Expected:** the public top-level type in the `exports` package works per standard rules; the type in the `opens`-only package **is not accessible at compile time**. Do not fix this by granting deep reflection when the intent is a public API.

### Exercise G — Static Methods Are Not Auto-Imported

**Prompt:** add `import module java.base;` and call `max(1, 2)`. Fix it without deleting the module import.

**Expected:** call `Math.max(1, 2)` or add `import static java.lang.Math.max;`. Module import does not directly import static methods.

### Exercise H — Named Module Without `requires`

**Prompt:** remove `requires java.sql;` from `example.report`'s `module-info.java` while keeping `import module java.sql;`.

**Expected:** the compiler rejects it because the module is not readable. Restore `requires java.sql;` rather than replacing `import module` with `--add-opens`.

### Exercise I — Testing Release Compatibility

**Prompt:** build `ModuleImports25.java` with:

```sh
javac --release 21 ModuleImports25.java
javac --release 25 ModuleImports25.java
```

**Expected:** `--release 21` fails with a syntax error, while `--release 25` succeeds on a JDK 25+ compiler. Do not use preview flags to circumvent minimum runtime requirements.

### Exercise J — Inspecting Module Descriptors

**Prompt:** run `java --describe-module java.sql` and `java --describe-module java.se` on JDK 25; note module exports and transitive dependencies.

**Expected:** able to explain why `java.sql` brings logging/XML APIs into scope and why `java.se` brings `java.base` APIs into scope from JDK 24/25 onward. No need to inspect JDK internal implementation files.

## 15. Review Questions and Answers

**Q1 — Does `import module java.base;` import every class in the JDK?**

**No.** It imports on demand the **public top-level types** in packages exported by `java.base` to the current module, plus eligible transitive cases per the JLS. It does not import `java.desktop`/`java.sql` or `jdk.internal.*` APIs.

**Q2 — In which Java version did `import module` become final?**

**JDK 25, JEP 511.** Java 23 was **first preview JEP 476**, and Java 24 was **second preview JEP 494**. For new code, use a 25+ compiler/JLS **without enabling preview**.

**Q3 — Does module import bring public types from unexported packages into scope?**

**No.** `public` is only one condition; **JPMS exports and module readability** must also hold. Qualified exports can vary by consumer module.

**Q4 — Why does `java.sql` let you use `Logger` and `XPath`?**

Because `java.sql` has **`requires transitive` dependencies** on modules exporting those types. Module import rules allow lookup of types reachable via transitive readability.

**Q5 — How does `import module` differ from `requires`?**

`import module` makes **simple names** usable within a source compilation unit; `requires` establishes a **module readability dependency** in `module-info.java`. Neither completely replaces the other.

**Q6 — Why is `List` ambiguous when importing `java.base` and `java.desktop`?**

The two modules export public types with the same simple name: `java.util.List` and `java.awt.List`. Fix it using a **single-type import**, a **package-on-demand import** under JDK 25 shadowing rules, or a **fully qualified name**.

**Q7 — If one file has a module import, can other files in the same package use the simple names?**

**No.** An import is scoped strictly to the **compilation unit containing the declaration**, never spilling over to other files even when compiled together.

**Q8 — Does `import module java.base;` import `Math.max` as a bare static method `max()`?**

**No.** It exposes type names; call `Math.max(...)` or add a separate `import static java.lang.Math.max;`.

**Q9 — Why is `--add-modules java.se` needed for a classpath program?**

Because `java.se` is not among the default roots in ordinary unnamed-module execution. Module import does not add a module to the resolved graph. For named modules, declare `requires` in the module descriptor.

**Q10 — Should `import module java.se;` be used by default in every file?**

No. Its huge scope easily causes name collisions and hides package dependencies. Use module imports selectively; files using just a few types are usually clearer with single-type imports.

## 16. Adoption Checklist and Conclusion

- [ ] Clearly distinguish **JDK 23 preview JEP 476** from **JDK 25 final JEP 511**.
- [ ] Use a maintained JDK/vendor; do not pick non-LTS Java 23 as a production baseline.
- [ ] Correct syntax: `import module M;`, where **M is a module name**.
- [ ] Place imports in the import declarations section, never in a method body.
- [ ] Confirm module M is **resolved and readable** in the build environment.
- [ ] For named modules, `module-info.java` still declares appropriate **`requires`**.
- [ ] Know that `import module` is scoped solely to the **current compilation unit**.
- [ ] Do not expect imports to propagate to other files in the same package.
- [ ] Know that short names cover only **accessible public top-level types**.
- [ ] Check `exports` / `exports ... to`, and do not confuse them with `opens`.
- [ ] Check `requires transitive` dependencies in the module descriptor.
- [ ] Do not assume plain `requires` behaves like `requires transitive`.
- [ ] Do not expect subpackages to be imported automatically by `import p.*;`.
- [ ] Do not expect nested type `Entry` to be imported individually via `import module`.
- [ ] Do not expect `Math.max` to be statically imported as `max()`.
- [ ] Test-compile on the target JDK to catch new **ambiguous simple names**.
- [ ] For `List`/`Date`/`Label`, prefer explicit imports when clarity matters.
- [ ] When combining `import p.*;` with module imports, rely on **JDK 24+/JLS 25** semantics.
- [ ] For `java.se` on the classpath, verify `--add-modules java.se`.
- [ ] Do not infer from `import module` that modules or classes are eagerly loaded at runtime.
- [ ] Do not use `--add-opens` to work around source import or export errors.
- [ ] If still supporting stable Java 21/23, keep traditional package/type imports.
- [ ] Compile finalized module imports with **`--release 25` or an appropriate newer JDK**.
- [ ] Do not carry Java 23 preview artifacts directly into a JDK 25/27 runtime.
- [ ] CI includes positive/negative compiler tests and JPMS/module-graph checks.
- [ ] Source imports are reviewed for **clarity and scope**, not brevity alone.
- [ ] Consult the JLS/JEP of the **exact target JDK** if behavior differs.

**Conclusion:** **`import module M;` is a type-name import mechanism with a well-defined compile-time scope**: it imports on demand **accessible public top-level classes/interfaces** from packages exported by M and exported packages reached through transitive readability. It **grants no JPMS permissions, imports no static members, affects no other files, and does not add modules to the module graph**. The enduring value of the Java 23 idea is the **finalized syntax in Java 25**; use module imports when they clarify API groups and trim boilerplate, while keeping explicit imports to prevent ambiguity and aid code review. **Do not carry assumptions from the JDK 23 preview into JLS Java 25/27 without verifying them.**

## Official References

- [JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476) — first preview in JDK 23.
- [Oracle Java 23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html) — initial syntax and concept.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — shadowing changes and `java.se`/`java.base` in JDK 24.
- [Oracle Java 24 — Module Import Declarations (Second Preview)](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — second preview guide.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) — finalized in JDK 25.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — `java.base`/`java.sql`/`java.se` examples, ambiguity, and `--add-modules java.se`.
- [Java SE 25 JLS §7.5 — Import Declarations, §7.5.5 Single-Module-Import](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5) — formal semantics of syntax and transitive imports.
- [Java SE 25 JLS §6.3 — Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3) — scope of imported types.
- [Java SE 25 JLS §6.4.1 — Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1) — precedence among module, package, and single-type imports.
- [Java SE 25 JLS §7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7) — `requires`, `requires transitive`, `exports`, `opens`.
- [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms final status in Java 25.
- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — current release reference.
- [Java SE 25 — java.lang.module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html) — module resolution and readability.
- [Oracle Java 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `--module-path`, `--add-modules`, and diagnostics.
- [Oracle Java 25 — java](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — `--add-modules`, `--module-path`, `--describe-module`.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing supported releases and JDKs.
