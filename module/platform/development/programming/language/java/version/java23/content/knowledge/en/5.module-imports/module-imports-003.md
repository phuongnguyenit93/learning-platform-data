# Handling Multiple Packages Exported from the Same Module

> **Chapter:** Import module — **JAVA_VERSION_JAVA23**. This lesson explains why **a single module can export multiple packages**, how `import module M;` brings public types from multiple packages into lookup scope, and specifically the problem of **type-name collisions within the very same module**. We will use real examples from `java.base`, `java.desktop`, and the Java Platform Module System (JPMS), while distinguishing the **preview status in Java 23** from the **finalized API/syntax in Java 25+**.

**Updated November 2026:** Module Import Declarations first appeared in **JDK 23 (JEP 476, preview)**, had a second preview in **JDK 24 (JEP 494)**, and **became an official language feature in JDK 25 (JEP 511)**; the syntax continues to be specified in the **Java Language Specification for JDK 27, `7.5.5**. When developing new applications on JDK 25–27, **no `--enable-preview`** is needed for `import module`. If you must support compiling/running on JDK 21/23/24 without preview features, use **single-type or package imports** rather than copying old preview instructions verbatim.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **module**, **package**, and **public top-level type**.
2. Understand the distinct roles of `exports p;`, `exports p to client;`, `opens p;`, and `requires m;`.
3. Explain why `import module java.base;` allows using `List`, `Path`, `Function`, `Collectors`, and `Duration` from **multiple packages exported by the same module**.
4. Know that `import module` is a **compile-time import-on-demand**, not a command that loads every class into memory.
5. Distinguish `import module java.desktop;` from per-package imports like `import java.awt.*;`.
6. Identify **two public types sharing the same simple name from two packages exported by the very same module**: `javax.swing.text.Element` and `javax.swing.text.html.parser.Element` in `java.desktop`.
7. Fix **ambiguous reference** errors using `single-type-import` or **fully qualified names**.
8. Distinguish **intra-module** collisions from collisions caused by **importing multiple modules**, such as `java.awt.List` and `java.util.List`.
9. Explain how **qualified exports**, **module readability**, and **`requires transitive`** strictly bound which types are imported.
10. Know that `import module` **does not replace `requires`** in a named module's `module-info.java`.
11. Inspect modules/exports via `java --describe-module` and compile positive/negative examples on the appropriate JDK.
12. Recognize that JDK 23 preview class files are not long-term cross-JDK compatible artifacts.
13. Structure code with clear imports to avoid collisions across JDK or dependency upgrades.
14. Write suitable tests for named modules, classpath applications, and custom runtime images.

**Prerequisites:** Familiarity with Java imports, packages, and basic `javac`; **JDK 25+** to run the **non-preview `import module`** examples. Additional `module-info.java` snippets are included for JPMS exercises. No GUI, external libraries, or network services are required.

## 2. Why Does a Module Commonly Export Multiple Packages?

Since Java 9, JPMS has allowed a module to **group multiple related packages** into a single deployable unit.

For example, the `java.base` module provides Java's foundation and exports numerous packages:

| Package Exported by `java.base` | Sample Public Top-Level Types | Purpose |
|---|---|---|
| `java.util` | `List`, `Map`, `TreeMap` | Collections |
| `java.util.function` | `Function`, `Predicate` | Functional interfaces |
| `java.util.stream` | `Stream`, `Collectors` | Stream processing |
| `java.nio.file` | `Path`, `Files` | File paths and I/O |
| `java.time` | `Duration`, `LocalDate` | Date and time |
| `java.math` | `BigDecimal`, `BigInteger` | Arithmetic |
| `java.net` | `URI`, `HttpURLConnection` | Basic networking |

These names are **examples**; `java.base` exports many more packages. Nor does it mean **every** package inside a module is public API: a module can contain **non-exported** packages.

~~~mermaid
flowchart TD
    A["Module java.base"] --> B["exports java.util"]
    A --> C["exports java.util.function"]
    A --> D["exports java.util.stream"]
    A --> E["exports java.nio.file"]
    A --> F["exports java.time"]
    B --> G["List / Map"]
    C --> H["Function"]
    D --> I["Stream / Collectors"]
    E --> J["Path"]
    F --> K["Duration"]
    L["import module java.base;"] --> M["Look up public top-level types<br/>from exported packages"]
    M --> B
    M --> C
    M --> D
    M --> E
    M --> F
~~~

**Core point:** A module **is not** a package. Consequently, a single `import java.util.*;` **does not** import `java.util.stream.Collectors` or `java.util.function.Function`. Module imports were designed specifically to address this multi-package case.

## 3. Single-Type, Per-Package, and Whole-Module Imports

Three styles are used in Java source files:

### 3.1. Single-Type Imports — Most Explicit

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.nio.file.Path;
import java.time.Duration;
~~~

The advantage is that reviewers immediately see which types are used. The drawback is that files using many parts of the same module accumulate many import lines.

### 3.2. Type-Import-On-Demand — Single-Package Scope

~~~java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;
import java.nio.file.*;
import java.time.*;
~~~

The `*` in `import java.util.*;` **does not include subpackages** such as `java.util.stream`; each package must be imported separately. Using multiple wildcard imports can also introduce simple-name collisions.

### 3.3. Single-Module-Import — Multiple Exported Packages Scope

~~~java
import module java.base;
~~~

Starting in **JDK 25**, this statement is **final** syntax. It makes public top-level types from packages exported by `java.base` candidates for **on-demand** name lookup, allowing code using `List`, `Function`, `Collectors`, `Path`, and `Duration` to avoid declaring each package individually.

| Syntax | Scope | What It Does Not Do Automatically |
|---|---|---|
| `import java.util.List;` | One specific type | Does not import every type in `java.util` |
| `import java.util.*;` | Accessible types in one package | Does not include `java.util.stream.*` |
| `import module java.base;` | Public top-level types from exported packages of the module (and certain exports from transitively readable modules) | **Does not** open internal packages, add static imports, or create a `requires` dependency |
| `import static java.lang.Math.max;` | One static member | Does not replace module import |

**There is no `import module java.base.*;`.** The only valid syntax is `import module <module-name>;`.

### 3.4. "Import-On-Demand" Does Not Mean Eager Loading

An import declaration is used by the compiler to resolve **simple name → canonical type name**. It does not force the JVM to instantiate `List`, initialize every class in the module, or allocate memory for the entire module at startup.

- Importing **does not** create a new runtime dependency merely because the import line exists in the file.
- Classes that are actually referenced and executed remain governed by **module readability, package exports, and runtime resolution**.
- If a type is never referenced, there is no reason to think it is loaded simply because of `import module`.

## 4. JDK 23 → 27 History: Do Not Teach Preview as Current API

| JDK | Status of Module Import Declarations | Proper Usage |
|---|---|---|
| **21–22** | No `import module` syntax yet | Use `import p.Type;` or `import p.*;` |
| **23** | **First Preview — JEP 476** | Test only with a **JDK 23** compiler/runtime and `--enable-preview` |
| **24** | **Second Preview — JEP 494** | Test only with a **JDK 24** compiler/runtime and `--enable-preview` |
| **25** | **Final — JEP 511** | `javac Example.java`, no preview flags needed |
| **26–27** | **Standard, actively supported** feature | Use like any ordinary Java language feature |

JDK 24 introduced several refinements and adjustments over the Java 23 preview, including rules for importing transitive dependencies and precedence when combining module imports with other import forms. **Do not assume every edge case of JEP 476 matches JLS JDK 27 identically.**

Examples in this lesson target **JDK 25–27** and avoid recreating obsolete preview APIs. Historical preview commands are shown solely to understand older Java 23 source code and upgrade plans.

## 5. Example 1: One Import for Multiple Packages in `java.base`

Create **`MultiPackageBase.java`** on JDK 25+:

~~~java
import module java.base;

public class MultiPackageBase {

    public static void main(String[] args) {
        List<String> words = List.of("apple", "mango", "pear");

        Function<String, String> firstLetter =
                word -> word.substring(0, 1);

        Map<String, Long> counts = words.stream()
                .collect(Collectors.groupingBy(
                        firstLetter,
                        TreeMap::new,
                        Collectors.counting()));

        Path report = Path.of("reports", "summary.txt");
        Duration ttl = Duration.ofMinutes(5);

        System.out.println("counts=" + counts);
        System.out.println("report=" + report.getFileName());
        System.out.println("ttl=" + ttl);
    }
}
~~~

### Where Do These Types Come From?

| Simple Name | Fully Qualified Type | Package |
|---|---|---|
| `List` | `java.util.List` | `java.util` |
| `Map` | `java.util.Map` | `java.util` |
| `TreeMap` | `java.util.TreeMap` | `java.util` |
| `Function` | `java.util.function.Function` | `java.util.function` |
| `Collectors` | `java.util.stream.Collectors` | `java.util.stream` |
| `Path` | `java.nio.file.Path` | `java.nio.file` |
| `Duration` | `java.time.Duration` | `java.time` |

All of these packages are **exported by `java.base`**.

### Compiling and Running

~~~shell
java --version
javac --version

# On JDK 25+:
javac --release 25 -encoding UTF-8 MultiPackageBase.java
java MultiPackageBase
~~~

Expected output:

~~~text
counts={a=1, m=1, p=1}
report=summary.txt
ttl=PT5M
~~~

`TreeMap` keeps keys in natural order, so the `counts` output is deterministic for this dataset. `report.getFileName()` avoids dependence on `/` vs `\` separators across operating systems.

**No `--enable-preview` is needed.** On a JDK 25/26/27 compiler that supports release 25, `--release 25` is valid. Asking to use this syntax while targeting **stable Java 23** is contradictory: `import module` in Java 23 was still in **preview**, so it cannot be used in a stable target-23 codebase.

### What If You Only Used `import java.util.*;`?

~~~java
import java.util.*;

// Function, Collectors, Path, Duration are NOT brought into scope
// by import java.util.*; alone.
~~~

With the same program, the compiler will fail to find simple names outside `java.util` unless appropriate imports are added. This shows why module imports are helpful when a module **exports multiple related packages**.

## 6. One Module Can Also Export Two Types with the Same Name

The key issue is not just saving `import` lines. When a module exports multiple packages, **two different packages can contain public top-level types sharing the same simple name**.

For example, within the single module **`java.desktop`**:

| Fully Qualified Name | Package | Kind |
|---|---|---|
| `javax.swing.text.Element` | `javax.swing.text` | `public interface` |
| `javax.swing.text.html.parser.Element` | `javax.swing.text.html.parser` | `public class` |

**Both packages are exported by `java.desktop`.** Therefore, even a single statement:

~~~java
import module java.desktop;
~~~

brings **two `Element` candidates** into on-demand scope. If the source file refers to the simple name `Element` without a higher-precedence declaration or import, the compiler cannot guess which type was intended.

This is explicitly documented in **Java Language Specification `7.5.5 (Example 7.5.5-3)**, not inferred from IDE auto-import behavior.

~~~mermaid
flowchart TD
    M["Module java.desktop"] --> P["exports javax.swing.text"]
    M --> Q["exports javax.swing.text.html.parser"]
    P --> A["interface Element"]
    Q --> B["class Element"]
    I["import module java.desktop;"] --> C["Simple name Element"]
    A --> C
    B --> C
    C --> E["Ambiguous reference if Element is used<br/>without disambiguation"]
~~~

### Collisions Happen Only When the Name Is Used

Merely writing `import module java.desktop;` **is not automatically an error**, because this mechanism imports types **on demand**. The compiler reports ambiguity only when it encounters a **reference to the simple name `Element`** without a precedence rule selecting a single type.

Do not misread this as "modules with duplicate names cannot be imported". The module imports cleanly; only ambiguous names that are **actually referenced** need disambiguation.

## 7. Example 2 (Negative Test): `Element` Collision Within `java.desktop` Alone

Create **`ElementAmbiguous.java`**:

~~~java
import module java.desktop;

public class ElementAmbiguous {

    static Element identity(Element value) {
        return value;
    }
}
~~~

Compile on **JDK 25+**:

~~~shell
javac --release 25 ElementAmbiguous.java
~~~

**Expected:** the compiler rejects it with an error like:

~~~text
error: reference to Element is ambiguous
  both interface javax.swing.text.Element
  and class javax.swing.text.html.parser.Element match
~~~

This is an **illustrative summary of the message**, not verbatim tool output captured during this lesson; exact paths, order, and wording depend on the compiler version.

### Why Does This Test Matter?

1. There is no `import module java.base;` or second module import.
2. **`java.desktop` alone** exports two packages containing a public type named `Element`.
3. Both are on-demand import candidates.
4. A method taking parameter `Element` lacks enough context to pick between the two canonical types.
5. Even though the JVM runtime contains both classes, **the error occurs at compile time** during name resolution.

**Do not use `--enable-preview` to "fix" ambiguous errors** on JDK 25+: the feature is already final, and the error stems from **name resolution**, not a missing feature gate.

## 8. Fixing the Collision with a Single-Type Import

The clearest fix when most of the file uses Swing text `Element` is an explicit import:

~~~java
import module java.desktop;
import javax.swing.text.Element;
~~~

A **single-type import** such as `import javax.swing.text.Element;` takes **higher precedence** than module-import-on-demand for the simple name `Element` in the same compilation unit. As a result:

- `Element` means **`javax.swing.text.Element`**.
- If the parser element is also needed, write **`javax.swing.text.html.parser.Element`** at the point of use.
- Do not declare both via **two single-type imports with the same simple name**, as that triggers a duplicate single-type import error.

### Example 3: Complete Program Using Multiple Packages from One Module

Create **`DesktopPackages.java`**:

~~~java
import module java.desktop;

// Specify the default Element for this file:
import javax.swing.text.Element;

public class DesktopPackages {

    public static void main(String[] args) {
        // java.awt.Color:
        Color color = Color.BLUE;

        // java.awt.event.KeyEvent:
        int enterCode = KeyEvent.VK_ENTER;

        // javax.swing.text.Element (single-type import):
        Element textElement = null;

        // Also in java.desktop, but a different package:
        javax.swing.text.html.parser.Element parserElement = null;

        // Opens no GUI window; can run headless.
        System.out.println("blue=" + color.getBlue());
        System.out.println("enter=" + enterCode);
        System.out.println("bothNull="
                + (textElement == null && parserElement == null));
    }
}
~~~

Compile and run on **JDK 25+** with module `java.desktop`:

~~~shell
javac --release 25 DesktopPackages.java
java DesktopPackages
~~~

Expected result:

~~~text
blue=255
enter=10
bothNull=true
~~~

### Four Different Packages/Types in One Program

| Reference | Package | Origin |
|---|---|---|
| `Color.BLUE` | `java.awt` | `import module java.desktop` |
| `KeyEvent.VK_ENTER` | `java.awt.event` | `import module java.desktop` |
| `Element textElement` | `javax.swing.text` | `import javax.swing.text.Element` takes precedence |
| `javax.swing.text.html.parser.Element` | `javax.swing.text.html.parser` | Fully qualified name; no import needed |

The program opens no GUI, makes no network connections, reads no external data, and needs no JavaFX. **It fully illustrates importing multiple exported packages from the same module**, including resolving a name collision inside that very module.

## 9. Three Strategies for Resolving Name Collisions

### 9.1. Specific Single-Type Import — Usually Preferred

~~~java
import module java.desktop;
import javax.swing.text.Element;

// Element → javax.swing.text.Element
~~~

This is best when the file predominantly uses **one `Element` type**, as the intent is unmistakable.

### 9.2. Fully Qualified Name at Use Sites

~~~java
import module java.desktop;

// Both types coexist without error when written in full:
class ElementPair {
    javax.swing.text.Element text;
    javax.swing.text.html.parser.Element parser;
}
~~~

Advantage: the code states the exact canonical type and does not rely on import precedence rules. Drawback: long names clutter the code if used frequently.

### 9.3. On-Demand Import of One Specific Package to Take Precedence

~~~java
import module java.desktop;
import javax.swing.text.*;

// Under the current JLS, a type-import-on-demand for a specific package
// shadows identically named candidates from a module-import-on-demand.
class SelectedByPackage {
    Element textElement;
}
~~~

This approach **can** resolve ambiguity under JDK 25–27 JLS shadowing rules, though for large APIs it still broadens the name scope. **Prefer explicit single-type imports** in production code or collision-prone places.

### No Import Aliases for Java Types

Java does not support syntax such as:

~~~java
// INVALID SYNTAX IN JAVA:
import javax.swing.text.Element as TextElement;
~~~

If you need two colliding types in the same file, pick **one single-type import** and write the **fully qualified name** for the other, or use FQNs for both.

## 10. Collisions Between Two Modules Are a Different Case

Beyond two `Element` types from **one module**, there is the classic collision when importing **two modules**:

~~~java
import module java.base;    // java.util.List
import module java.desktop; // java.awt.List
~~~

Two canonical types share the same simple name:

| Simple Name | Fully Qualified Name | Module |
|---|---|---|
| `List` | `java.util.List` | `java.base` |
| `List` | `java.awt.List` | `java.desktop` |

### Negative Example (Does Not Compile)

File **`TwoModulesAmbiguous.java`**:

~~~java
import module java.base;
import module java.desktop;

public class TwoModulesAmbiguous {
    static List value() {
        return null;
    }
}
~~~

`List` is ambiguous per JLS `7.5.5`. You cannot fix it by **swapping the order of the two `import module` lines**: import order is not a reliable precedence mechanism.

### Deliberate Fix

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class TwoModulesResolved {
    static List<String> names() {
        return List.of("a", "b");
    }

    static java.awt.List awtListTypeOnly() {
        return null;
    }
}
~~~

The snippet above is a complete Java source file when saved as **`TwoModulesResolved.java`**. It instantiates no AWT widgets at runtime; `java.awt.List` appears only in the return type. `import java.util.List;` disambiguates the generic `List<String>`, while AWT `List` is fully qualified.

**The central scenario of this lesson remains the single module `java.desktop`**: you do not need two modules to encounter simple-name collisions.

## 11. Note: Collisions Can Also Surface When Upgrading the JDK

When upgrading the JDK, a module may export additional packages or add **new public top-level types** to an already exported package. Because `import module M;` imports **many more types** on demand than a handful of explicit single-type imports, source code can **become ambiguous** on a simple name that previously had only one meaning.

For example, in current JDKs, when importing both `java.base` and `java.desktop`, besides `List` there is also `Label`:

- `java.awt.Label` in `java.desktop`.
- `java.lang.classfile.Label` in `java.base` (Class-File API finalized in JDK 24).

If code uses `Label` without a higher-precedence single-type import, the compiler may report it as ambiguous.

**Do not blame JDK upgrades for every import error.** When an error occurs, read **both canonical type names** listed by the compiler and inspect new APIs/modules; do not blame file ordering or packaging when the issue is name resolution.

### Style Recommendations for Long-Lived Projects

- Use `import module` for exploratory/learning code or cohesive single-module APIs where imports are easy to audit.
- In large codebases, prefer **single-type imports** for collision-prone names like `List`, `Date`, `Element`, and `Label`.
- If a type is used only rarely, write its **fully qualified name** inline.
- Avoid scattering `import module java.se;` broadly just to save a few import lines; the huge scope creates more collisions.
- When upgrading the JDK, always **recompile from source**; binary compatibility does not guarantee source name resolution stays identical when exported APIs expand.

## 12. `exports`, `opens`, and `requires` Determine the Exact Set of Imported Types

`import module M;` does not mean "every class in module M is usable". What gets imported depends on **package exports**, module **readability**, and individual type **accessibility**.

### Unqualified and Qualified Exports

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    exports com.example.catalog.spi to com.example.partner;
}
~~~

- `api`: public top-level types in the package are exported publicly; consumers must still **read** the module.
- `spi`: exported exclusively to the named module `com.example.partner`.
- `com.example.catalog.internal`: if it exists without an `exports` clause, public classes inside **do not become public module API**.
- Classpath applications / the unnamed module **do not automatically receive** exports qualified specifically to `com.example.partner`.

### `opens` Is Not `exports`

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    opens com.example.catalog.internal to some.framework;
}
~~~

`opens` grants **reflective access** under JPMS rules; it does not let source code reference types in the internal package as if the module had exported it.

### `requires` Differs from `import module`

| Syntax | Where Placed? | Effect |
|---|---|---|
| `requires com.example.catalog;` | Consumer's `module-info.java` | Establishes **module readability** |
| `requires transitive M;` | `module-info.java` | Propagates readability to modules reading the consumer |
| `exports p;` | Library's `module-info.java` | Public API package |
| `exports p to X;` | `module-info.java` | API accessible only to named module X |
| `opens p;` | `module-info.java` | Reflective access; does not replace compile-time exports |
| `import module M;` | Java source | **Imports names on demand** from accessible exported packages |

**In a named module**, if the module named in `import module M;` is not readable, the compiler reports a **compile-time error**. There is no mechanism that "sees the import and auto-adds `requires`". This is explicitly stated in JLS `7.5.5`.

## 13. `requires transitive`: Importing Exports of Related Modules

The set of types supplied by `import module M;` also includes public top-level types from exported packages of modules **read by the current module by virtue of reading M**, via relations such as `requires transitive`.

Oracle's official example:

~~~java
import module java.sql;
~~~

It brings in not only public types from `java.sql`, but also types from exported packages of transitively read modules such as **`java.logging`** and **`java.xml`** per the current descriptors. **Those are module names**, not two package names.

### Model from the Java Language Specification

The declarations below are **pseudocode module descriptors**, not a single compilable Java file:

~~~java
// M0/module-info.java:
module M0 {
    requires M1;
}

// M1/module-info.java:
module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;
    requires transitive M4;
    requires M5;
}

// M4/module-info.java:
module M4 {
    exports p10;
}

// M5/module-info.java:
module M5 {
    exports p11;
}
~~~

For a source file inside M0:

~~~java
package q;
import module M1;
class C {
}
~~~

The compiler puts public top-level types into on-demand scope according to this table:

| Package | Module-Imported into M0? | Why |
|---|---|---|
| `p1` | Yes | Publicly exported by M1 |
| `p2` | Yes | Conditionally exported by M1 specifically to M0 |
| `p3` | No | Exported only to M3 |
| `p10` | Yes | M1 `requires transitive M4`, and M4 exports p10 |
| `p11` | No | M1 only `requires M5` (non-transitive) |

This diagram follows **Example 7.5.5-1 of JLS JDK 27**. To compile it for real, you must create **complete sources, module descriptors, and types** for each module and package.

**Key point:** `requires transitive` expands **readability**, while `import module` decides **which names enter source scope**. Even when a module can read a dependency, not every source file in that module automatically imports all simple names from the dependency.

## 14. Custom Lab: Two Packages Exporting `Result` in the Same Module

Instead of relying solely on `java.desktop`, let's build two named modules:

1. `com.example.analytics` exports packages `ingest` and `report`.
2. `com.example.client` reads the analytics module and uses **two `Result` types from different packages**.

### Directory Tree

~~~text
module-import-lab/
└── src/
    ├── com.example.analytics/
    │   ├── module-info.java
    │   └── com/example/analytics/
    │       ├── ingest/Result.java
    │       └── report/Result.java
    └── com.example.client/
        ├── module-info.java
        └── com/example/client/Main.java
~~~

### Library Module

File `src/com.example.analytics/module-info.java`:

~~~java
module com.example.analytics {
    exports com.example.analytics.ingest;
    exports com.example.analytics.report;
}
~~~

File `src/com.example.analytics/com/example/analytics/ingest/Result.java`:

~~~java
package com.example.analytics.ingest;

public record Result(String source) {
}
~~~

File `src/com.example.analytics/com/example/analytics/report/Result.java`:

~~~java
package com.example.analytics.report;

public record Result(int total) {
}
~~~

Their canonical names are **distinct**, so this is completely valid:

~~~text
com.example.analytics.ingest.Result
com.example.analytics.report.Result
~~~

No rule forbids **two different packages** in the same module from each having a public top-level type with the simple name `Result`.

### Client Module

File `src/com.example.client/module-info.java`:

~~~java
module com.example.client {
    requires com.example.analytics;
}
~~~

File `src/com.example.client/com/example/client/Main.java`:

~~~java
package com.example.client;

import module com.example.analytics;

// Pick Result from the ingest package for the simple name.
import com.example.analytics.ingest.Result;

public final class Main {
    public static void main(String[] args) {
        Result input = new Result("csv");

        com.example.analytics.report.Result report =
                new com.example.analytics.report.Result(42);

        System.out.println("source=" + input.source());
        System.out.println("total=" + report.total());
    }
}
~~~

- `requires com.example.analytics;` establishes **readability**.
- `import module com.example.analytics;` brings both exported packages into import-on-demand scope.
- `import com.example.analytics.ingest.Result;` specifies the meaning of simple name `Result`.
- `com.example.analytics.report.Result` is written in full where the other type is needed.

### Compiling and Running on JDK 25+

From `module-import-lab/`, Bash/Linux/macOS:

~~~bash
javac --release 25 --module-source-path src \
  -d mods \
  -m com.example.analytics,com.example.client

java --module-path mods \
  --module com.example.client/com.example.client.Main
~~~

PowerShell using a single line per command:

~~~powershell
javac --release 25 --module-source-path src -d mods -m com.example.analytics,com.example.client
java --module-path mods --module com.example.client/com.example.client.Main
~~~

Expected result:

~~~text
source=csv
total=42
~~~

This runs **exploded modules** from the output directory; the lab does not require packaging separate JARs. You can package modular JARs in real projects, provided you re-verify the module path and dependencies in the final artifacts.

### Negative Test: Deleting One Import Line

Remove only the following line from `Main.java`:

~~~java
import com.example.analytics.ingest.Result;
~~~

Keep `import module com.example.analytics;` and `requires com.example.analytics;`. Expect the compiler to report **`Result is ambiguous`**, because two packages exported by the **same module** both define a type named `Result`. Restoring the single-type import fixes it.

**Do not delete `exports com.example.analytics.report;` just to spare consumers an error** if that API is already published by the library. For a brand-new library you are designing, choosing clearer names (`IngestResult`, `ReportResult`) usually makes the API easier to use.

## 15. How Do Classpath and Named Modules Differ?

| Criterion | Classpath / Unnamed Module | Named JPMS Module |
|---|---|---|
| Has `module-info.java` | No | Yes |
| Declaring `requires M;` | No syntax in source | Usually needed if M is a dependency |
| `import module java.base;` | Works on JDK 25+ | Works on JDK 25+ |
| `import module java.desktop;` | Works when module is resolved/readable | Must be readable (typically via `requires java.desktop;`) |
| `exports p to X;` | Does not receive exports restricted to X | Accessible if this is the named module X |
| Running | `java -cp ... Main` | `java --module-path ... -m M/Main` |

In a full JDK, standard modules like `java.desktop` are normally resolved in the **default roots** of the unnamed module; therefore `DesktopPackages.java` on the classpath compiles without `module-info`. For custom modules outside the image, configure the **module path** and, when needed, `--add-modules`.

### The `java.se` Case

~~~java
import module java.se;
~~~

`java.se` is an aggregator module: it exports no packages directly, but declares `requires transitive` edges. On current JDKs, it can import a vast set of public types across Java SE modules.

However, Oracle notes that `java.se` **is not a default root module** of classpath applications; for example, you must explicitly resolve it via `--add-modules java.se` where appropriate:

~~~shell
javac --add-modules java.se --release 25 Example.java
~~~

`Example.java` is a placeholder for real source. **Do not overuse `java.se`** just to cut down imports: it expands the set of simple names to resolve and increases collisions. JDK 24 also changed transitive dependence on `java.base`, so do not extrapolate JDK 23 preview behavior to the finalized release.

## 16. Limits: Module Import Is Not Static Import, Class Loading, or Module Exports

### Does Not Import Static Members

~~~java
import module java.base;

class MathExample {
    int maxOf(int a, int b) {
        return Math.max(a, b);
    }
}
~~~

`import module java.base;` does not let you call `max(a,b)` directly. To omit the `Math.` prefix, you still need:

~~~java
import static java.lang.Math.max;
~~~

### Does Not Separately Import Nested Types as Simple Names

`Map.Entry` is a **nested type**, not a top-level type directly imported by a module import. Use:

~~~java
Map.Entry<String, Integer> entry;
~~~

or explicitly import `java.util.Map.Entry` if you want to write `Entry`.

### Does Not Load Every Class in the Module at Startup

`import module` participates only in **compile-time name resolution**; it does not cause the JVM to initialize all classes or instantiate objects across exported packages. Do not attach performance or memory assumptions to import counts.

### Does Not Guarantee Desktop GUI Execution

Referencing `Color`, `KeyEvent`, and `Element` in `java.desktop` compiles on a headless server without a GUI, but opening windows depends on **headless mode, a display server, and the event dispatch thread**. This lesson deliberately avoids opening a GUI to keep focus on module and package semantics.

## 17. Inspecting Modules and Public Exports with JDK Tools

On a full runtime:

~~~shell
java --version
javac --version

java --list-modules
java --describe-module java.base
java --describe-module java.desktop
java --describe-module java.sql
~~~

Look for `exports javax.swing.text` and `exports javax.swing.text.html.parser` in the output of `java --describe-module java.desktop`; those are the two packages causing the `Element` collision.

When inspecting custom modules:

- Check `requires` in the consumer's `module-info.java`.
- Verify whether the module/library exports the package of the desired type.
- Confirm the JDK/runtime image includes the dependent modules.
- Read the exact two **canonical type names** in ambiguity diagnostics.
- Do not assume a module's mere existence is enough: it must still be **resolved, readable, and exported** to the consumer.

**Note:** `java --describe-module` shows a module's descriptor in the JDK/runtime. It does not replace the compiler in verifying **qualified exports and readability** for a specific consumer.

## 18. Version Matrix and Preview Rules

| Compiler/Runtime | When Using `import module` | How to Handle |
|---|---|---|
| JDK 21/22 | Syntax does not exist | Use single-type or package imports |
| JDK 23 | JEP 476 **preview** | Study only on JDK 23 with `--enable-preview` |
| JDK 24 | JEP 494 **second preview** | Study only on JDK 24 with `--enable-preview` |
| **JDK 25** | **Final JEP 511** | `javac --release 25`, no preview |
| JDK 26/27 | Still final | `javac --release 25`/`26`/`27` per compiler/runtime floor |

Commands **strictly for historical reference** on actual JDK 23:

~~~shell
javac --enable-preview --release 23 DesktopPackages.java
java --enable-preview DesktopPackages
~~~

This is **not** a recommended production workflow today. When running JDK 25/27 `javac`, you cannot re-enable JDK 23 preview via `--enable-preview --release 23`; preview features are tied to the **matching compiler release**. Artifacts built with preview features carry class-file **minor version 65535** and cannot be assumed compatible with JVMs of other releases.

### Non-Preview Fallback Working on Java 23

File `PortableDesktop.java`:

~~~java
import java.awt.Color;
import java.awt.event.KeyEvent;
import javax.swing.text.Element;

public class PortableDesktop {
    public static void main(String[] args) {
        Color c = Color.BLUE;
        int enter = KeyEvent.VK_ENTER;
        Element text = null;
        javax.swing.text.html.parser.Element parser = null;

        System.out.println(c.getBlue());
        System.out.println(enter);
        System.out.println(text == null && parser == null);
    }
}
~~~

This source uses imports that were already stable before Java 23 and compiles with `javac --release 23 PortableDesktop.java` on a compiler still supporting that target. If the product requires Java 21, the types used here already existed then too, though you must check all project dependencies and the overall source level.

## 19. Migrating from Traditional Imports to Module Imports

1. Determine the **minimum supported runtime**. If you still support stable JDK 21/23/24 without preview, **do not switch source** to finalized JDK 25 syntax.
2. Inspect module descriptors/exports using `java --describe-module` or library docs.
3. Pick files with many imports from **a single module**; replace them with `import module M;` when the readability gain is clear.
4. Compile with `--release 25` or higher per your runtime floor.
5. When `Element`, `List`, `Label`, or other collision-prone names appear, add explicit **single-type imports**.
6. If the consumer is a named module, check `requires M;`; if the library uses qualified exports, confirm it exports to that consumer.
7. Run unit/integration tests, artifact smoke tests, and check custom runtime images for required modules.
8. When upgrading the JDK, vendor, or dependencies, **recompile** to catch new exported types causing name collisions.
9. Do not keep `--enable-preview` just because of historical Java 23 articles: from JDK 25 onward, the feature is final.
10. If switching imports creates too much ambiguity, keeping **explicit imports** is the sensible choice for maintainability.

| Scenario | Import Choice |
|---|---|
| Small demo using many parts of `java.base` | `import module java.base;` |
| Code using multiple `Element`/`List` types | Single-type import + FQN |
| Library supporting stable JDK 21/23 | Traditional imports, no preview |
| Named module missing dependency | Fix `requires`, not import order |
| Non-exported internal package | Use a contract-compliant public API |
| Only a couple of types needed | Single-type import is easier to review |
| Custom JDK image missing `java.desktop` | Fix runtime packaging/module graph |
| App with sandbox or reflection needs | `import` does not replace `opens`/security policy |

## 20. Common Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| JDK 21 compiler rejects `import module` | Syntax did not exist yet | Use traditional imports or upgrade JDK |
| JDK 23/24 reports preview disabled | Feature was preview-only then | Enable preview only when testing on that exact JDK |
| `--enable-preview --release 23` fails on JDK 27 | Preview belongs only to the current compiler release | Migrate to final syntax and target 25+ |
| `reference to Element is ambiguous` with **only** `java.desktop` | Two exported packages both define `Element` | Import the specific type or use FQN |
| `reference to List is ambiguous` | `java.util.List` and `java.awt.List` | Single-type import / FQN |
| `reference to Label is ambiguous` | `java.lang.classfile.Label` and `java.awt.Label` | Single-type import / FQN |
| `module M not found` | Module not on module path/image | Fix resolution, dependencies, runtime |
| `module M is not read` | Consumer does not read the module | Fix `requires` / module graph |
| `package ... not visible` | Package not exported to consumer | Use public exported API / adjust design |
| `opens p` still fails compilation | Reflection access differs from compile access | Needs `exports` or an appropriate API |
| Static method `max` not found | Module import does not import static methods | Call `Math.max` or add `import static` |
| Simple name `Entry` not found | Nested type is not independently imported | Use `Map.Entry` or single-type import |
| JVM crashes in container without desktop | Runtime image lacks module or GUI environment | Check image; do not confuse compile success with headless runtime |
| JDK 23 preview binary fails on JDK 25 JVM | Preview binaries are tied to their release | Recompile finalized source |
| Compiles in IDE, fails in CI | Compiler JDK/`--release` mismatch | Pin toolchain and compile matrix |
| Module import suddenly turns ambiguous after JDK upgrade | New type added to exported packages | Use single-type import/FQN and update tests |

## 21. Practice Exercises

1. List five packages exported by `java.base` and one public type from each.
2. Rewrite `MultiPackageBase.java` using explicit single-type imports.
3. Use only `import java.util.*;` and explain why `Collectors` and `Path` have no simple names.
4. Explain why `import module` is import-on-demand rather than loading every class.
5. Compile `ElementAmbiguous.java` and identify the **two packages inside `java.desktop`**.
6. Fix `ElementAmbiguous` using a single-type import.
7. Write source code using both `javax.swing.text.Element` and `javax.swing.text.html.parser.Element` via FQNs.
8. Compile `DesktopPackages.java` and verify `blue=255`, `enter=10`.
9. Compile `TwoModulesAmbiguous.java`, contrasting it with the single-module case.
10. Test `import javax.swing.text.*;` alongside `import module java.desktop;` on JDK 25+.
11. Explain why `import ... as ...` is not valid Java syntax.
12. Build two custom exported packages both containing `Result` following Section 14's lab.
13. Delete the client's single-type import and explain the compiler's ambiguity error.
14. Delete `requires com.example.analytics;` and explain the readability error.
15. Change one `exports` to `exports ... to client;`, and test with a different consumer.
16. Replace `exports` with `opens`, and explain why compile-time access disappears.
17. Using M0/M1/M4/M5, explain why `p10` is available while `p11` is not.
18. Use `java --describe-module java.desktop` to locate both exported packages containing `Element`.
19. With `import module java.base;`, why does `Math.max` work while bare `max` does not?
20. For `Map.Entry`, when must you use the nested name or an explicit import?
21. Compare `javac --release 23` and `--release 25` for module-import source on JDK 27.
22. Distinguish JEP 476, JEP 494, and JEP 511, and identify when the feature became final.
23. Write fallback source for stable Java 23 using single-type imports.
24. Propose a migration plan for a library moving from stable JDK 23 to JDK 25 LTS.
25. Write CI positive and negative compile tests for both `Element` and `List`.
26. Explain why `import module java.desktop;` does not guarantee a GUI can run inside a headless container.
27. Design type names `IngestResult`/`ReportResult` to minimize collisions in a custom API.

**Completion criteria:** You can use **one `import module` to import public types from multiple exported packages**, explain the **two `Element` types inside module `java.desktop`**, resolve ambiguity with single-type imports or FQNs, distinguish `exports`/`requires`/`opens`, and complete a custom-module lab with two `Result` types in separate packages. Production examples target **finalized JDK 25–27**, avoiding obsolete JDK 23 previews.

## 22. Official and Currently Applicable References

1. OpenJDK, [JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476) — historical JDK 23 preview milestone.
2. OpenJDK, [JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — JDK 24 second preview.
3. OpenJDK, [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — finalized feature in JDK 25.
4. Oracle, [Module Import Declarations — JDK 23](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html) — initial preview status.
5. Oracle, [Module Import Declarations — JDK 24](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — second preview status.
6. Oracle, [Module Import Declarations — JDK 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — Java base, desktop, `java.se` examples and ambiguity resolution.
7. Oracle, [JLS JDK 27 `7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.5.5) — current contract for exported packages, readability, transitive imports, and `Element` collisions.
8. Oracle, [`java.base` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html) — exported packages.
9. Oracle, [`java.desktop` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/module-summary.html) — the two `javax.swing.text` packages.
10. Oracle, [javax.swing.text.Element — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/text/Element.html) — interface.
11. Oracle, [javax.swing.text.html.parser.Element — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/text/html/parser/Element.html) — class.
12. Oracle, [javac — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `--module-source-path`.
13. Oracle, [java — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — module path, `--module`, `--describe-module`.
14. Oracle, [java.lang.module package — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/package-summary.html) — module resolution and readability.
15. Oracle, [Java Language Changes by Release — JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms permanent status in Java 25.

> **Remember:** `import module java.base;` brings `List`, `Path`, `Function`, `Collectors`, and `Duration` from **multiple packages of one module** into source scope. Yet `import module java.desktop;` exposes **two public `Element` types with the same simple name from two exported packages**; using `Element` unqualified is ambiguous. **Use a single-type import or a fully qualified name.** `import module` does not replace `requires` or `exports`. The feature was preview-only in JDK 23/24 and **finalized in JDK 25**, remaining standard in JDK 27.
