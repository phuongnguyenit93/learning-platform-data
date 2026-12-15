# Status: First Preview in Java 23, Finalized in Java 25

## 1. Orientation: Which Java 23 Lessons Still Apply Today?

**Module Import Declarations** let you import **accessible public types** from the packages exported by a module with a single statement:

```java
import module java.base;
```

This feature debuted in **Java 23 as a first preview (JEP 476)**, was refined in **Java 24 as a second preview (JEP 494)**, and **officially became part of the Java language in Java 25 (JEP 511)**. On **JDK 25, 26, and 27**, you can use it **without `--enable-preview`**.

This lesson belongs to the **Import module** chapter of the `JAVA_VERSION_JAVA23` module. Its direct topic is **"Status: first preview in Java 23, finalized in Java 25"**: not just learning the syntax, but also knowing **when the syntax has stable, production-ready value**, what changed between the two previews, the constraints of the Java Platform Module System (JPMS), and how to avoid bringing old preview build practices into modern projects.

The context of the Java 23 learning module covers Javadoc Markdown, tooling, libraries, and the evolution of the Java language. Among these, **module import** is a prime example of a **language feature moving from preview to final**. You should not treat a Java 23 preview code snippet verbatim as the "current standard" when the finalized Java 25 syntax already exists.

**Key takeaway:** `import module M;` is **a mechanism for bringing type names into the scope of a source file**. It **does not automatically download libraries**, **does not replace `requires` in `module-info.java`**, **does not open access to internal packages**, and **does not automatically bring static methods into scope**.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately explain the roadmap **JEP 476 (JDK 23 preview) → JEP 494 (JDK 24 second preview) → JEP 511 (JDK 25 final)**.
2. Write `import module java.base;` on JDK 25+, and compile with `javac --release 25` without any preview flags.
3. Explain **public top-level types** in exported packages and in modules read indirectly via `requires transitive`.
4. Distinguish between `import module`, `import java.util.*`, `import static`, `requires`, `exports`, `opens`, and `--add-modules`.
5. Resolve **ambiguous simple names** such as `List` or `Label` when multiple modules are imported.
6. Understand `import module java.se;` and when `--add-modules java.se` is required in an **unnamed module**.
7. Apply module imports in **ordinary Java source**, **named modules**, and **compact source files** in the proper JDK 25 context.
8. Choose valid build/runtime versions and avoid compiling Java 25 syntax as if the application still directly targets Java 21/23.
9. Plan adoption with proper testing, weighing the benefit of fewer import lines against the risk of type-name collisions.

## 2. Status Table Across JDK Releases

| JDK Release | JEP | Status of Module Import | Correct Interpretation |
| --- | --- | --- | --- |
| **JDK 21–22** | No JEP in the language yet | **`import module` is not supported**. | Code using this syntax cannot compile at older source levels. |
| **JDK 23** | [JEP 476](https://openjdk.org/jeps/476) | **First Preview** | First allowed importing packages exported by a module; not yet a final feature. |
| **JDK 24** | [JEP 494](https://openjdk.org/jeps/494) | **Second Preview** | Added the rule that **type-import-on-demand takes precedence over module import**, allowed `requires transitive java.base`, and made `java.se` transitively require `java.base`. |
| **JDK 25 LTS** | [JEP 511](https://openjdk.org/jeps/511) | **FINAL / permanent** | Finalized module imports with no major changes compared to the JDK 24 second preview. |
| **JDK 26** | JEP 511 already final | **Continues as standard syntax** | No `--enable-preview` needed for module imports. |
| **JDK 27** | JEP 511 already final | **Continues as standard syntax** | When writing new code, use JDK 25+ semantics and the current JLS. |

**Reference date:** November 29, 2026. As of this date, **JDK 25 is LTS**, and JDK 27 is a released version. Java 23 is kept in this material to understand the **feature's history**, not as a recommendation to revert to a non-LTS JDK for new code.

Official sources:

- [Oracle — Java Language Changes JDK 23](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): module import first preview.
- [Oracle — Java Language Changes JDK 24](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): second preview and refinements.
- [Oracle — Java Language Changes JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): finalized under JEP 511.
- [Oracle — Java Language Changes JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): confirms the status of finalized features.
- [JLS Java SE 25 — `7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): official language specification.

### 2.1. Timeline to Remember the "Preview → Final" Milestones

```mermaid
flowchart LR
    A["JDK 23 • 2024\nJEP 476\nFirst Preview"] --> B["JDK 24 • 2025\nJEP 494\nSecond Preview"]
    B --> C["JDK 25 • 2025\nJEP 511\nFINAL"]
    C --> D["JDK 26 • 2026\nStandard syntax"]
    D --> E["JDK 27 • 2026\nStandard syntax"]
```

**The target milestone to remember is Java 25, not Java 23.** You can study the origin in JEP 476, but production source code should target the **finalized JLS** if a project adopts module imports.

## 3. Why Did Java Need to Add `import module`?

Java has long provided several forms of imports:

```java
// Importing individual types:
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Stream;
import java.util.stream.Collectors;

// Or importing all public top-level types in a package:
import java.util.*;
import java.util.function.*;
import java.util.stream.*;
```

A **module** such as `java.base` exports many packages: `java.util`, `java.util.function`, `java.util.stream`, `java.nio.file`, `java.time`, and others. Even when you only want to use types residing in the same module, before JEP 476 you still had to write **multiple package imports**.

Starting in Java 25:

```java
import module java.base;
```

brings into lookup scope all **public top-level classes and interfaces** belonging to the packages that `java.base` exports to the current source. For small programs, demos, or applications whose API usage is spread across `java.base`, import boilerplate can drop significantly.

**What it is NOT:** `import module java.base;` does **not** import **all packages of every module in the JDK**, nor does it import all **static methods** of `java.lang.Math`. It only operates according to the **package exports and readability rules** defined in the JLS.

### 3.1. Get the Names Right: Module, Package, and Type Are Three Different Things

| Example | Nature | Usage |
| --- | --- | --- |
| `java.base` | **Module name** | `import module java.base;` |
| `java.util` | **Package name** | `import java.util.*;` |
| `java.util.List` | **Public interface** | `import java.util.List;` |
| `java.lang.Math.max` | **Static method** | Call `Math.max(...)` or `import static java.lang.Math.max;` |
| `java.desktop` | **Module name** | `import module java.desktop;` |
| `java.sql` | **Module name**, which also has a package of the same name | `import module java.sql;` and `import java.sql.Connection;` are **two different import forms**. |
| `java.se` | **Aggregator module** | `import module java.se;` when the module is resolved/read. |

Common mistakes:

```java
// WRONG: java.util is a package, not a module.
import module java.util;

// WRONG: java.base is a module, not a package name.
import java.base.*;

// WRONG: module import does not have wildcard syntax on the module name.
import module java.base.*;
```

These examples are **intentionally invalid**; do not put invalid lines into production source files.

## 4. Syntax of `import module M;` and Effective Scope

JLS Java SE 25 defines:

```text
SingleModuleImportDeclaration:
    import module ModuleName ;
```

Valid examples:

```java
import module java.base;
import module java.sql;
import module java.desktop;
```

Module imports are **import-on-demand**, bringing type candidates into **the scope of a compilation unit/source file**. They **do not generate classes, do not add runtime fields/methods, and do not pull every library into a JAR**. Only the type names actually referenced are resolved.

According to **JLS `7.5.5**, a module import imports on demand:

1. **Public top-level classes/interfaces** in packages that module `M` **exports to the current module**.
2. Types in packages exported from modules that the current module **reads indirectly by reading `M`**, typically involving `requires transitive`.

The **public** and **exports** requirements are crucial: package-private types, non-exported packages, or packages conditionally exported only to other modules **do not automatically become accessible**.

### 4.1. When a Module Exports Many Packages

```java
import module java.base;

public final class TypesFromBase {
    List<String> users = List.of();
    Map<String, Integer> counts = Map.of();
    Path file = Path.of("data.txt");
    LocalDate today = LocalDate.of(2026, 11, 29);
}
```

Even though `List`, `Map`, `Path`, and `LocalDate` belong to different packages, all of them are exported by `java.base`. A single module import is enough for the compiler to resolve these **type names** when there are no conflicts.

### 4.2. Importing Does Not Make Everything Public

```java
import module java.base;

// The line below does NOT mean you are allowed to use
// an internal type from a non-exported package:
// jdk.internal.misc.Unsafe unsafe;
```

You should not use `--add-exports` or reflective `--add-opens` to bypass JPMS just because a module import does not grant access to internal packages. JDK internals may change or disappear between releases.

### 4.3. A Source File Can Have Multiple Module Imports

```java
import module java.base;
import module java.sql;
```

Declaring the same module import **twice in the same file** is redundant with respect to name-importing effect; it adds no extra capability. Consider importing as few modules as needed to reduce the chance of simple-name collisions.

## 5. Runnable Example on JDK 25–27: `BaseImports25.java`

The file **`BaseImports25.java`** below uses **only a single module import** and calls APIs across multiple packages in `java.base`:

```java
import module java.base;

public final class BaseImports25 {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Binh", "An");

        Map<Integer, Long> byLength = names.stream()
                .collect(Collectors.groupingBy(
                        String::length,
                        TreeMap::new,
                        Collectors.counting()));

        Path report = Path.of("reports", "summary.txt");
        LocalDate date = LocalDate.of(2026, 11, 29);
        Instant instant = Instant.parse("2026-11-29T03:00:00Z");

        System.out.println("By length: " + byLength);
        System.out.println("Report file: " + report.getFileName());
        System.out.println("Date: " + date);
        System.out.println("Instant: " + instant);
    }
}
```

In the code above, the types exposed by the module import are:

- `List`, `Map`, `TreeMap`: `java.util`.
- `Collectors`: `java.util.stream`.
- `Path`: `java.nio.file`.
- `LocalDate`, `Instant`: `java.time`.

**No hidden package imports added automatically by an IDE are used**. The code contains only `import module java.base;`, directly demonstrating the finalized feature.

### 5.1. Compiling and Running

Use **JDK 25 or later**:

```bash
java --version
javac --version

javac --release 25 BaseImports25.java
java BaseImports25
```

Expected output:

```text
By length: {2=1, 3=1, 4=1}
Report file: summary.txt
Date: 2026-11-29
Instant: 2026-11-29T03:00:00Z
```

`TreeMap` makes key order in the output predictable; `getFileName()` avoids dependence on Windows/Linux path separators. The program **does not write an actual file**, it only constructs a `Path` object.

**No `--enable-preview` is required** because JDK 25 finalized module imports.

### 5.2. Why Not Set `--release 23` or `--release 24`?

`javac --release 25` requires a sufficiently recent compiler (JDK 25+). If you switch to `--release 23` or `--release 24` on a JDK 25/27 compiler, **`import module` was not standardized at that source level**; newer JDKs **do not support re-enabling old preview features** via `--enable-preview --release 23`.

**Warning:** Using `-source 23 -target 23` on a newer compiler is not a valid way to slip Java 25 syntax into an artifact claiming to run on JDK 23. Choose a minimum Java version that is genuinely appropriate.

## 6. Preview Roadmap: How Did Java 23 and Java 24 Differ from Java 25?

### 6.1. Java 23 — JEP 476, First Preview

JDK 23 introduced the form:

```java
import module java.base;
```

with the goal of **bulk-importing exported packages** with one statement. This was a **preview language feature**, not a final API. At the time, trying it out typically required:

```bash
# ONLY a historical command on actual JDK 23; NOT recommended
# for new production projects in 2026.
javac --enable-preview --release 23 Example23.java
java --enable-preview Example23
```

The commands above **must not be carried over verbatim to JDK 25/27**: with `--enable-preview`, the compiler only supports **preview features of the specific compiler release being run**. It does not provide an archive of past JDK preview source syntax.

### 6.2. Java 24 — JEP 494, Second Preview and Key Improvements

JDK 24 refined the design:

1. **Type-import-on-demand declarations shadow module imports**, allowing authors to use `import java.awt.*;` to prioritize that package's types ahead of types brought in by a module import.
2. **Modules are allowed to declare `requires transitive java.base;`** (previously disallowed because modules implicitly depend on `java.base`).
3. **`java.se` transitively requires `java.base`**, so `import module java.se;` can genuinely import the entire Java SE API under the new rules.

These three points are very valuable for understanding the **final semantics** on JDK 25+.

In JDK 24, the feature was still in preview, and testing it in a historical environment required the corresponding JDK 24 flags. When applying it today, however, **do not treat the JEP 494 preview as the final standard**.

### 6.3. Java 25 — JEP 511, Final

According to [Java SE 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html), module imports **became permanent/final with no significant changes from the JDK 24 preview**.

What to use:

```bash
# Final syntax, JDK 25+:
javac --release 25 BaseImports25.java
java BaseImports25
```

**Do not enable preview.** Adding `--enable-preview` on JDK 25/27 can accidentally enable **other preview features** of that release, complicating builds and tooling; module imports **do not need it**.

### 6.4. JDK 26 and 27

On JDK 26/27, module imports remain **standard syntax**. A project targeting Java 25 can compile using a JDK 27 compiler with `--release 25` and run the artifact on JDK 25+ (depending on dependencies). If other language features or APIs introduced only in JDK 27 are used, you must raise the minimum target accordingly.

**Historical conclusion:** JEP 476 was the starting milestone, JEP 494 clarified the rules, and JEP 511 is the **stable language contract** to use when building new code.

## 7. How Does Module Import Differ from Package Import?

All three of the following can bring `List` into scope:

```java
import java.util.List;
```

```java
import java.util.*;
```

```java
import module java.base;
```

However, **their import breadth and name-resolution precedence differ**.

| Syntax | Scope Imported | Advantages / Drawbacks |
| --- | --- | --- |
| `import java.util.List;` | **One specific type**. | Unambiguous, avoids many name collisions. |
| `import java.util.*;` | Public top-level types in **one package**. | Concise, but can conflict with another package. |
| `import module java.base;` | Public top-level types in **multiple exported packages** of the module and eligible indirectly read exports. | Very concise, but easily increases simple-name collisions. |
| `import static java.lang.Math.max;` | One **static member**. | Not equivalent to a module import. |
| `import static java.lang.Math.*;` | Static members of type `Math`. | Module import **does not replace it**. |

### 7.1. Using Module Import Does Not Shorten Static Method Calls

```java
import module java.base;

public class StaticDemo25 {
    public static void main(String[] args) {
        System.out.println(Math.max(5, 8));
        // max(5, 8); // invalid without a static import.
    }
}
```

Module import makes the **type name `Math`** available; it does not automatically bring the static method `max` into scope. To call `max` without `Math.`, you need:

```java
import static java.lang.Math.max;
```

Do not write `import static module java.base;` because **that syntax does not exist**.

### 7.2. Clarity Matters More Than Import Line Count

For large multi-module libraries, explicit imports help with:

- Code review: makes it obvious which package each type comes from.
- IDE refactoring: avoids pulling in an identically named symbol after a dependency change.
- API design: keeps source files dependent only on specific classes.
- Security/architecture audits: makes the dependency surface explicit.

For demos, unit tests, small utilities, or code using many APIs from the same module, `import module` can improve readability. **Do not force replacing every single-type import across a project**.

## 8. Ambiguity: `List` and `Label` When Importing Multiple Modules

When you import two modules with many public types, they may share the same simple name.

Example that **intentionally fails to compile**:

```java
import module java.base;
import module java.desktop;

public class Ambiguous25 {
    public static void main(String[] args) {
        List<String> data = List.of("A", "B");
        Label label = new Label("OK");
        System.out.println(data.size() + label.getText());
    }
}
```

On JDK 25+:

- `java.util.List` (interface) and `java.awt.List` (class) share the name `List`.
- `java.lang.classfile.Label` (interface, official API since JDK 24+) and `java.awt.Label` (class) share the name `Label`.

Because **module imports are on-demand**, the type names `List` and `Label` become **ambiguous**. The compiler reports **reference to ... is ambiguous** rather than guessing a type based on how you intend to use it.

### 8.1. Fixing It with Single-Type Imports

```java
import module java.base;
import module java.desktop;

import java.util.List;
import java.awt.Label;

public class Resolved25 {
    public static void main(String[] args) {
        List<String> data = List.of("A", "B");
        Label label = new Label("OK");
        System.out.println(data.size() + label.getText());
    }
}
```

Compile and run:

```bash
javac --release 25 Resolved25.java
java Resolved25
```

Output:

```text
2OK
```

`import java.util.List;` and `import java.awt.Label;` are **single-type imports**, which take precedence over on-demand candidates from module imports. In this example, `new Label("OK")` only constructs an AWT object without displaying a UI, so it can run in many headless environments; if the runtime image lacks `java.desktop`, module availability must be handled separately.

### 8.2. `import java.awt.*;` Can Also Shadow Module Imports

Since **JEP 494 (JDK 24 preview)** and as finalized semantics in **JEP 511 (JDK 25)**:

```java
import module java.base;
import module java.desktop;
import java.awt.*;
```

A **type-import-on-demand** such as `import java.awt.*;` takes precedence over `import module` declarations for type names present in `java.awt`. However, this brings in many type names from `java.awt`; if you specifically want `java.util.List`, **a single-type import `import java.util.List;` remains clearer**.

### 8.3. When You Do Not Want Any Import to Take Precedence

You can use a **fully qualified type name** inline:

```java
java.util.List<String> items = java.util.List.of("A");
java.awt.Label label = new java.awt.Label("OK");
```

This is useful if there are only a few call sites and the author wants to keep both types from different packages in the same file.

**Do not treat ambiguous import errors with `--add-exports` or `--enable-preview`.** This is a **Java language name-resolution** issue, not a module encapsulation or preview-feature problem.

## 9. `import module java.sql;` and `requires transitive`

Module import not only pulls packages exported directly by a module, but also accounts for **module readability from transitive dependencies**.

According to Oracle JDK 25, `import module java.sql;` imports public types from `java.sql` as well as APIs exported indirectly from `java.logging` and `java.xml` via `java.sql`'s `requires transitive` declarations.

### 9.1. Illustrating Type Origins

```mermaid
flowchart LR
    A["import module java.sql;"] --> B["java.sql exported packages"]
    A --> C["requires transitive -> java.logging"]
    A --> D["requires transitive -> java.xml"]
    B --> E["Connection / DriverManager"]
    C --> F["Logger"]
    D --> G["Source / TransformerFactory"]
```

Conceptually:

- `Connection` is a type in `java.sql`.
- `Logger` belongs to `java.util.logging` in module `java.logging`.
- `Source` belongs to `javax.xml.transform` in module `java.xml`.

Note that **a module export does not mean packages are nested**. These public types still live in **their own packages**, while the module import lets you write their simple names.

### 9.2. Named Module Demo Runnable on JDK 25+

Expected practice directory layout:

```text
src/
└── com.example.reports/
    ├── module-info.java
    └── com/
        └── example/
            └── reports/
                └── ReportMain.java
```

**`src/com.example.reports/module-info.java`**:

```java
module com.example.reports {
    requires java.sql;
}
```

**`src/com.example.reports/com/example/reports/ReportMain.java`**:

```java
package com.example.reports;

import module java.sql;

public final class ReportMain {
    public static void main(String[] args) {
        System.out.println(Connection.class.getName());
        System.out.println(Logger.class.getName());
        System.out.println(Source.class.getName());
    }
}
```

Compile on JDK 25+:

```bash
javac --release 25 \
  --module-source-path src \
  -d mods \
  -m com.example.reports

java --module-path mods \
  -m com.example.reports/com.example.reports.ReportMain
```

Expected output:

```text
java.sql.Connection
java.util.logging.Logger
javax.xml.transform.Source
```

**Why does `module-info.java` still need `requires java.sql;`?** Module import controls **which type names can be written in short form**, whereas `requires` describes the **module dependency/readability** of the named module. `import module java.sql;` **does not automatically insert `requires` into the descriptor** and does not alter the runtime graph.

**Why didn't we add `requires java.logging;` / `java.xml;` in the example?** `java.sql` already expresses the appropriate transitive readability according to the JLS; for custom modules you build, check actual dependency descriptors rather than assuming every `requires` is transitive.

## 10. Distinguishing `import module` from JPMS `requires`, `exports`, `opens`

Syntaxes containing the word `module` are frequently confused with one another:

| Syntax | Where Written | Role |
| --- | --- | --- |
| `import module java.sql;` | Inside a **Java source file**, before class/interface (or in a modular compilation unit). | Allows **importing type names on demand**. |
| `requires java.sql;` | Inside `module-info.java` | The current module **reads module** `java.sql`. |
| `requires transitive java.sql;` | Inside `module-info.java` | Exposes the module dependency to modules that read the current module. |
| `exports com.example.api;` | Inside the providing module's `module-info.java` | Allows other modules to access the package's public types. |
| `exports com.example.internal to friend;` | Inside the providing module's descriptor | Qualified export exclusively to module `friend`. |
| `opens com.example.domain;` | Inside the module descriptor | Governs deep reflection access; **does not export type names** to arbitrary code. |
| `--add-modules M` | Compiler/launcher CLI | Adds module `M` to the set of **root modules to resolve** in the appropriate context. |
| `--add-reads`/`--add-exports` | Special JPMS CLI flags | Adjusts readability/exports from the command line; **should not serve as a long-term substitute for proper descriptors**. |

### 10.1. Importing Cannot Break Encapsulation

A module `com.vendor.lib` might contain package `com.vendor.internal` without **exporting** it. The statement:

```java
import module com.vendor.lib;
```

**does not** bring non-exported internal classes into the scope of accessible types. `exported packages` define the public API surface, which is why module import aligns cleanly with modular libraries.

### 10.2. Importing Does Not Mean Class Loading

A module import does not cause the JVM to immediately load every class in the module, nor does it allocate memory for all types. Importing applies only to **compile-time name resolution**. Which classes and methods end up referenced depends on the actual source code.

### 10.3. Can `import module` Be Used in a File Outside a Named Module?

**Yes.** The JLS allows module imports in **ordinary compilation units** belonging to the unnamed module. A small Java program `public class App` does not need a `module-info.java` just to use:

```java
import module java.base;
```

This reduces boilerplate for small programs while preserving all JPMS boundaries.

## 11. `import module java.se;` — Why It Is Special and Needs `--add-modules`

`java.se` is an **aggregator module**: it does not directly export packages itself like `java.base`, but holds `requires transitive` declarations to Java SE modules. Since **JDK 24/JEP 494**, `java.se` also **transitively requires `java.base`**. Therefore:

```java
import module java.se;
```

can import the **entire public Java SE API surface** from eligible directly/transitively exported modules, including `java.base`.

### 11.1. Why Is Using It Everywhere Discouraged?

A broad module import increases name collisions, for example:

- `java.awt.List` and `java.util.List`.
- `java.awt.Label` and `java.lang.classfile.Label`.
- Various `Element` types in different packages.

Furthermore, large modular projects should declare specific dependencies, avoiding overly broad dependencies that obscure API coupling.

**When is `java.se` appropriate?** Demos/one-off tools exploring multiple APIs, or specialized programs with a concrete reason to use many Java SE modules. Most applications are better off choosing `java.base` and narrower modules.

### 11.2. Example `JavaSe25.java` (Unnamed Module)

```java
import module java.se;

// Explicitly select List when using a very broad import.
import java.util.List;

public final class JavaSe25 {
    public static void main(String[] args) {
        List<String> messages = List.of("Hello", "Java 25");
        System.out.println(messages);
        System.out.println(Connection.class.getName());
    }
}
```

For an unnamed module, Oracle's documentation notes that `java.se` **is not in the default set of root modules**. You must therefore include it in module resolution:

```bash
javac --release 25 --add-modules java.se JavaSe25.java
java --add-modules java.se JavaSe25
```

**Do not omit `--add-modules java.se` and then be surprised when the import fails with an unreadable/unresolved module error** in an unnamed-module project. `--add-modules` is **not a preview flag**; it is a **module resolution option**.

### 11.3. Named Module Equivalent

If the application is a named module, the descriptor can declare:

```java
module com.example.broad {
    requires java.se;
}
```

and the source file:

```java
import module java.se;
```

However, consider the **overly broad dependency on the entire Java SE API** and use specific `requires` clauses when a large project needs clear architectural boundaries.

## 12. Module Imports and Compact Source Files in JDK 25+

A related feature—though **not identical** to JEP 511—is **JEP 512 — Compact Source Files and Instance Main Methods**, finalized in **JDK 25**.

In a **compact source file**, the compiler **implicitly imports all public top-level types from packages exported by `java.base`**, equivalent to having:

```java
import module java.base;
```

at the top of the file. Thus, a JDK 25 demo can look like:

**`HelloCompact25.java`**:

```java
void main() {
    List<String> names = List.of("Lan", "Minh");
    IO.println(names);
}
```

Run:

```bash
java HelloCompact25.java
```

Expected:

```text
[Lan, Minh]
```

**Important notes:**

- This is a **compact source file**, not an ordinary class containing an explicit `public static void main`.
- `java.lang.IO` is final in JDK 25; do not copy old preview calls to `java.io.IO` as current API.
- Implicit importing of `java.base` applies to **compact source files**, not ordinary source files.
- In an ordinary compilation unit, only `java.lang.*` is imported implicitly by default; to access other packages, you need explicit package imports or a module import.
- Although compact source files are convenient for learning, multi-package/service applications should still be organized deliberately with classes and modules.

**Do not turn this guide into a lesson on Java 23's preview `IO` syntax.** The focus is the relationship: **finalized module imports** are the mechanism enabling compact files to have concise syntax.

## 13. When to Use in Projects and When to Avoid?

### 13.1. Appropriate Cases

- Teaching examples using `List`, `Map`, `Path`, `LocalDate`, and `Stream` from `java.base`.
- Small CLI tools using APIs across many packages of the same module.
- Unit tests or experimental code where import lines outnumber logic.
- JDK 25+ applications with clear coding conventions and few ambiguous types.
- Modules with cohesive APIs, well-structured exports, and compatibility discipline.

### 13.2. Cases Requiring Caution

- Public libraries that still support **JDK 17/21/23/24**.
- Large codebases with many `java.desktop`/`java.base` imports causing `List`/`Label` collisions.
- Teams enforcing explicit imports for dependency auditing and code review.
- Multi-JDK builds or IDEs/plugins that do not yet uniformly support Java 25 grammar.
- Incorrect JPMS module descriptors; module import cannot fix a missing `requires`.
- Internal or third-party library modules whose exports change across versions, altering the set of imported names.
- Using `java.se` without a clear need, making the import scope excessively broad.

**Decisive point:** reducing import lines is a **readability** benefit, not a runtime performance requirement. There is no evidence that a single `import module` line alone makes an application run faster or use less RAM.

### 13.3. Suggested Code Style Rules

1. In production code, prefer **explicit single-type imports** when names are prone to collision.
2. Use `import module java.base;` for source files referencing many types from `java.base` when it genuinely improves readability.
3. Avoid importing all of `java.se` unless there is a verified justification.
4. Do not mix `import module java.base;` with many unnecessary unused explicit imports; keep the code clean.
5. Configure IDE auto-import for Java 25+ grammar so formatters do not break or rewrite statements unexpectedly.
6. Review **import diffs** in code reviews when upgrading libraries or adding modules.
7. If a codebase has a `--release 21` baseline, do not introduce Java 25 syntax into it.
8. Before switching, document the minimum supported JDK and verify the CI toolchain/runtime.

## 14. Maven and Gradle: Locking Compiler JDK and `--release`

`import module` is a **Java compiler feature**, not a dependency added from Maven Central or Gradle. Build tools simply need to run a **JDK 25+ compiler** with **source level 25+**.

### 14.1. Maven

Partial `pom.xml` example for a project with a minimum runtime of **JDK 25**:

```xml
<properties>
  <maven.compiler.release>25</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.16.0</version>
      <configuration>
        <release>25</release>
      </configuration>
    </plugin>
  </plugins>
</build>
```

This configuration assumes the project already has the remaining appropriate POM sections. Run a compatible Maven/JDK and plugin version:

```bash
mvn -version
mvn clean verify
```

If a Maven Wrapper is present, use `./mvnw` per project convention. **Record the exact JDK Maven uses**, not just `JAVA_HOME` in a different shell. `--enable-preview` is not needed for finalized module imports.

### 14.2. Gradle Kotlin DSL

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

Run the wrapper:

```bash
./gradlew --version
./gradlew clean test
```

To use a JDK 25 toolchain, the **Gradle version must support the corresponding JDK** and toolchains must be discoverable/downloadable per policy. Java 27 can also compile code targeting 25 with `--release 25`; verify wrapper compatibility with the actual daemon/compiler JDK.

### 14.3. Project Still Needs to Run on JDK 21?

You cannot put `import module java.base;` into a baseline source file and tell the compiler to emit a Java 21 artifact via `--release 21`. You must choose one of:

1. **Keep explicit imports `import java.util.List;`** to support target 21.
2. **Raise the minimum JDK to 25** and migrate source files after proper migration/testing.
3. **Separate a dedicated source set/artifact for JDK 25+** if the product ships multiple targets; testing and packaging overhead must be justified.

**Do not use `-source 21 -target 21` as a workaround** to access JDK 25 language features. `--release` is the proper way to declare a target for libraries running on older runtimes.

## 15. Common Compilation Errors and Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `module imports are a preview feature` | Using a JDK 23/24 compiler or preview source target. | For current code, upgrade compiler/target to **JDK 25+**; do not keep old preview flags. |
| `module imports are not supported in -source 21` | Source target is below 25. | Use explicit imports or raise the JDK baseline. |
| `invalid flag: --release 25` | `javac` is too old or the toolchain points elsewhere. | Check `javac --version`, build tool wrapper, and actual compiler JDK. |
| `reference to List is ambiguous` | Both `java.awt.List` and `java.util.List` are in scope. | Add `import java.util.List;` or use the fully-qualified name. |
| `reference to Label is ambiguous` | Both `java.awt.Label` and `java.lang.classfile.Label` are in scope. | Explicitly import the target type or use its full name. |
| `package ... is not visible` | Package is not exported or module is not read. | Fix JPMS `requires`/`exports` properly; do not rely on module import to bypass them. |
| `module not found: ...` | Module does not exist in the image or module path. | Check `java --list-modules`, `--module-path`, and dependencies. |
| `module java.se does not read ...` / resolution error | `java.se` is not resolved as a root in the unnamed module. | Use `--add-modules java.se` when genuinely needed. |
| `import module` not recognized in IDE | IDE/language server uses an old grammar/toolchain. | Upgrade IDE/plugin/JDK configuration for Java 25 compatibility. |
| Source compiles on JDK 27 but fails on JDK 21 | Bytecode/API target ≥ 25, not runtime 21. | Run on minimum runtime 25+ or compile 21-compatible source. |
| Wrote `import module java.util;` | Confused a **package name** with a **module name**. | Use `import module java.base;` or `import java.util.*;`. |
| Enabled `--enable-preview` but still fails | Preview flags do not solve module resolution or ambiguity. | Fix source imports and module declarations/paths. |

**Avoid parsing full exact diagnostic message text** in automated tests because compiler errors vary by vendor and version. Primary tests should check the **exit code** and confirm the failure condition is properly understood.

## 16. Regression Test Suite When Migrating from Traditional Imports

### 16.1. Test Matrix

| Case | JDK/Source | Input | Expected |
| --- | --- | --- | --- |
| M01 | JDK 25, `--release 25` | `BaseImports25.java` | Compiles and runs successfully; deterministic output. |
| M02 | JDK 27, `--release 25` | Same source | Succeeds without preview flags. |
| M03 | JDK 25+, `--release 21` | `import module java.base;` | **Compile failure** as expected for Java 25 syntax. |
| M04 | JDK 25+, `--release 25` | `Ambiguous25.java` | **Compile failure** due to `List`/`Label`. |
| M05 | JDK 25+, `--release 25` | `Resolved25.java` | Succeeds after adding single-type imports. |
| M06 | JDK 25+, `--release 25` | Named module `com.example.reports` | `requires java.sql` and module import work together. |
| M07 | JDK 25+, `--release 25` | `JavaSe25.java` with `--add-modules java.se` | Succeeds; module graph resolves cleanly. |
| M08 | JDK 25+ | `HelloCompact25.java` | Final compact source; `List` and `IO` work. |
| M09 | JDK 25+ | Source with `import module java.util;` | **Compile failure** due to invalid module name. |
| M10 | JDK 25+ | Access to non-exported package | **Compile failure**; encapsulation holds. |
| M11 | JDK 25+ custom image | Imports module missing from runtime image | Resolution/availability error; requires proper runtime image. |
| M12 | JDK 25+ | Clean checkout in IDE/Maven/Gradle | Toolchain and source version must match consistently. |

### 16.2. What Counts as Passing?

- **Positive tests** compile and run on the supported JDK/OS.
- **Negative tests** fail **intentionally** and are never "fixed" with preview flags or `--add-exports`.
- **Ambiguity errors** are resolved by explicit type selection.
- **The runtime** includes the modules actually needed by application dependencies.
- **Source compatibility** with the minimum JDK is verified via `javac --release <minimum>`.
- **JDK 25/27** yield consistent semantics even if tool or compiler diagnostic wording differs.

### 16.3. Don't Test Only One Small Example

For projects migrating imports at scale, also include:

1. Full clean multi-module builds.
2. Unit tests for classes whose imports changed.
3. Static analysis/IDE inspections for ambiguous and unused imports.
4. JPMS tests covering module descriptors and service loading.
5. Integration tests with custom `jlink` runtime images if the application uses them.
6. Security audits ensuring no reliance on `jdk.internal.*`.
7. Compatibility tests on the minimum runtime JDK.
8. A CI gate blocking unnecessary `--enable-preview` flags.

## 17. Misconceptions About Preview/Final Status

| Misconception | Accurate Understanding |
| --- | --- |
| "Module import was already final in Java 23." | **False**: Java 23 was **first preview, JEP 476**. |
| "Java 24 finalized module imports." | **False**: Java 24 was **second preview, JEP 494**. |
| "JDK 25 still needs `--enable-preview` because the feature began in 23." | **False**: **JEP 511 finalized it in 25**. |
| "Java 27 reverted module import back to incubator." | False: the feature **remains standard**. |
| "`import module java.base;` imports all of Java SE." | No; Java SE is broader than `java.base`—use `java.se` if you need full Java SE with proper resolution. |
| "`import module java.se;` is always resolved in an unnamed module." | False: it typically requires `--add-modules java.se`. |
| "Module import replaces `requires` in `module-info.java`." | False: it only resolves simple names and creates no readability dependency. |
| "It lets you use `jdk.internal.*`." | No: module exports and access checks still apply. |
| "Module import causes the JVM to load every class into RAM." | No: imports affect **compile-time name resolution**. |
| "Module import automatically imports static methods." | No: use static imports or qualify through the type. |
| "`java.util` is a module." | No: `java.util` is a package in `java.base`. |
| "`import module java.base.*;` is valid." | Syntax error; module names do not take wildcards. |
| "The compiler automatically picks `java.util.List` if `java.awt.List` is also present." | No: equal-priority on-demand candidates are ambiguous. |
| "Only single-type imports shadow a module import." | Since JDK 24/JEP 494, **package on-demand imports also shadow** module imports. |
| "`import module java.sql;` cannot let you write `Logger`." | It can, because `java.sql` `requires transitive java.logging`. |
| "Passing `--release 21` allows Java 25 syntax too." | False: `--release` constrains source syntax and APIs to that release. |
| "Without `module-info.java`, `import module` cannot be used." | False: ordinary source files in the unnamed module can use it too. |
| "Module import noticeably cuts runtime memory/CPU." | No such guarantee; the main benefit is **syntax/import boilerplate reduction**. |
| "Once final, every IDE and build tool supports it immediately." | No: you still must choose compilers and tooling that support Java 25+. |

## 18. Practice Exercises

1. Open JEPs 476, 494, and 511; write a 3-milestone timeline and the corresponding release statuses.
2. Run `BaseImports25.java` on JDK 25+; list the packages of `List`, `Collectors`, `Path`, and `LocalDate`.
3. Remove `import module java.base;` from `BaseImports25.java`; observe which types fail to resolve.
4. Rewrite `BaseImports25.java` using single-type imports; compare line count and readability.
5. Try compiling a module-import source file with `--release 21`; explain why the new syntax cannot be used in a JDK 21 library.
6. Create `Ambiguous25.java` per the example; observe the `List`/`Label` errors.
7. Add `import java.util.List;` and `import java.awt.Label;`; run `Resolved25.java`.
8. Try `import java.awt.*;` alongside both module imports; explain the shadowing rule from JEP 494.
9. Use fully qualified names instead of explicit imports; what are the pros and cons in code reviews?
10. Write `StaticDemo25.java` and try calling `max(5,8)` with only a module import; fix it with `import static`.
11. Create the named module `com.example.reports`; use `requires java.sql;` and `import module java.sql;` to print the names of `Connection`, `Logger`, and `Source`.
12. Remove `requires java.sql;` from the descriptor; distinguish a readability error from a missing-import error.
13. Create `JavaSe25.java`; compare compiling with and without `--add-modules java.se`.
14. Explain why `java.se` needed transitive `java.base` starting in JDK 24 and how it affects `import module java.se;`.
15. Run `HelloCompact25.java`; why don't you need to write `import module java.base;` in a compact source file?
16. In an ordinary class, omit `import module java.base;` while still using `List`; why is `java.lang.*` not enough?
17. Configure a Maven/Gradle build using toolchain 25 and target 25; verify the JDK 25+ runtime.
18. If a library still has a minimum JDK of 21, propose how to keep source compatible without module imports.
19. Write three negative tests: wrong module name, non-exported package, ambiguous `List`; why shouldn't you try to fix them with `--enable-preview`?
20. Draft a code-review policy table: how should module imports be used in demos, unit tests, and production libraries?
21. Compare `import module` with `requires transitive` in the module graph; give a case where module import does not change module dependencies.
22. Cross-check JLS `7.5.5` and JDK 27 docs to confirm module imports remain final.

### Checklist Before Using in a Real Codebase

- [ ] Clearly understand **JEP 476/JDK 23 first preview → JEP 494/JDK 24 second preview → JEP 511/JDK 25 FINAL**.
- [ ] Compiler/toolchain is **JDK 25+** and target is `--release 25` or higher.
- [ ] `--enable-preview` is not used solely for module imports.
- [ ] Source does not belong to a baseline that must run on JDK 17/21/23/24.
- [ ] Real module names are used, not confused with package names.
- [ ] Imported types are public and in accessible exported packages.
- [ ] `module-info.java` still declares appropriate `requires` when in a named module.
- [ ] Non-exported internals are not bypassed with `--add-exports` just to salvage an import.
- [ ] `List`/`Label` and other simple-name collisions are handled.
- [ ] Module import is not mistaken for a static import.
- [ ] `java.se` is used only when the broad scope is acceptable and `--add-modules`/`requires` are configured.
- [ ] Compact source files follow JDK 25 final behavior rather than old preview `java.io.IO`.
- [ ] Clean Maven/Gradle builds and IDE/language-server versions are tested.
- [ ] CI runs on the exact target JDK and verifies actual output/runtime behavior.
- [ ] Negative compile tests and JPMS/module-path tests are included.
- [ ] Documentation/code style states clearly when explicit imports are preferable.
- [ ] No unsubstantiated performance/memory claims are made.
- [ ] JDK 25–27 docs are checked before applying patterns from Java 23-era blog posts.

## 19. Official Sources and Conclusion

### 19.1. JEPs and Standardization History

- [JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): **JDK 23**, first preview.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): **JDK 24**, added shadowing rules and transitive `java.base`.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): **JDK 25**, final.
- [Oracle — Java 23 Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): first preview status.
- [Oracle — Java 24 Language Changes](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): second preview.
- [Oracle — Java 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): finalization.
- [Oracle — Java 27 Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): reference through the current release.

### 19.2. Language Guides and JPMS

- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `import module java.base`, ambiguous `List`/`Label`, `java.se`, and compact source files.
- [Oracle JDK 27 — Module Import Declarations](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html): current release guide.
- [Java SE 25 JLS — `7.5 Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5): import forms and resolution rules.
- [Java SE 25 JLS — `7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): semantics, readability, transitive exports, ambiguous types.
- [Java SE 25 JLS — `7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `exports`, and module descriptors.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): finalized in JDK 25; compact sources have an implicit `import module java.base`.
- [Oracle JDK 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release` and compiler flags.
- [Oracle Java Toolchain Guide — `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): inspecting module dependencies when migrating.

### 19.3. Summary

**Remember:** The syntax **`import module M;` first appeared in preview in Java 23 (JEP 476)**, was improved in Java 24 (JEP 494), and became **FINAL in Java 25 (JEP 511)**; it remains standard syntax on **JDK 26/27**. When using it today, **no `--enable-preview` is needed**—just an appropriate JDK and source level. A module import brings **public top-level types in exported packages** of the module and eligible indirectly read modules into **the source file's name scope**; it **does not replace `requires`, does not bypass encapsulation, does not import static methods, and does not cause the JVM to load every class**. For `List`/`Label` conflicts, prefer **single-type imports** or fully qualified names; for `java.se` in an unnamed module, watch for `--add-modules java.se`. Apply this only to code with a **JDK 25+** minimum and run CI/module-path tests; for libraries still supporting Java 21/23, keep traditional imports rather than forcing old compilers to understand syntax finalized in a later release.
