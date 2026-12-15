# Hands-On Practice Using Official Java 25+ Syntax

> **Import module Chapter · Java 23 — updated November 29, 2026.** The `import module M;` syntax was introduced as a **preview feature in JDK 23 (JEP 476)**, remained in preview in **JDK 24 (JEP 494)**, and became an **official language feature in JDK 25 (JEP 511)**. This lesson **practices on JDK 25 LTS or JDK 27**, without relying on outdated preview guides or enabling `--enable-preview` unnecessarily. The goal is to apply module imports in the right places, understand their boundaries with the Java Platform Module System (JPMS), and avoid name collisions when multiple modules export types sharing the same simple name.

## 1. Objectives and Outcomes

After this lesson, learners will be able to:

1. Correctly use **`import module java.base;`** in Java 25+ source code and understand why one statement replaces multiple `import java.util.*`, `import java.util.function.*`, and `import java.util.stream.*` lines.
2. Compile and run a Java application **without `module-info.java`** while still using a module import.
3. Use **`import module java.sql;`**, recognizing that public types from **`requires transitive`** dependency modules are also brought into on-demand scope.
4. Identify **name ambiguity** such as `java.util.List` versus `java.awt.List`, and fix it using a single-type import or a fully qualified name.
5. Distinguish **`import module M;`** from **`requires M;`**: import affects only name lookup within a compilation unit, whereas `requires` declares dependency/readability in the module graph.
6. Properly use **`import module java.se;`** with **`--add-modules java.se`** in a program running in the unnamed module, rather than assuming `java.se` is resolved as a default root.
7. Compile a **named module** project with `module-info.java` using the proper module path and run it via `java -m`.
8. Build a CI checklist covering source compatibility, import maintenance, and negative tests, understanding that **module import does not open internal access**.

### Scope and Conventions

In this lesson, programs named `*.java` use **finalized JDK 25+ syntax** and do not rely on other preview APIs. Commands in the hands-on sections are **instructions to run in the learner's own workspace**, not requests to modify files in this learning module repository. Examples marked **"intentionally invalid"** are solely for observing compiler errors; they must **not** be included in release builds.

**Operating systems:** single-line `javac`/`java` commands work identically on Bash and Windows PowerShell. Multi-line commands specific to PowerShell or Bash are labeled explicitly. Use JDK 25 as the baseline, but verify the actual JDK version with `java -version`/`javac -version`; JDK 27 also supports the finalized syntax.

## 2. From Java 23 Preview to Official Java 25 Language Feature

| Release | JEP | Status of `import module` | Current Guidance |
|---|---|---|---|
| **JDK 23** | **JEP 476** | First preview. | Study only for historical context; do not pick Java 23 preview syntax/flags as a baseline for new projects. |
| **JDK 24** | **JEP 494** | Second preview; adjusted precedence for type-import-on-demand and `java.se`. | Understand the design evolution; no need to run an end-of-cycle runtime. |
| **JDK 25 LTS** | **JEP 511** | **Final/permanent**. | Use `javac --release 25`, **do not use `--enable-preview`**. |
| **JDK 26 / 27** | Inherits JEP 511 | **Remains official**. | Test against the JDK in use; if targeting Java 25 binaries, pass `--release 25`. |

**Why does a Java 23 lesson run on JDK 25?** Java 23 was when the idea appeared; by Java 25, the language feature stabilized enough to be taught as production-ready style. A class compiled with `--release 25` requires a runtime compatible with Java 25 class files; it **will not run on Java 21/23** just by adding a flag.

### Setup

On a machine with **JDK 25 LTS** (not just a JRE):

```bash
java -version
javac -version
java --list-modules
```

Verify:

- `java` and `javac` come from **the same JDK/toolchain** declared by the project, not accidentally picked up from a different `PATH` entry than `JAVA_HOME`.
- The module list includes **`java.base`, `java.sql`, and `java.se`** in a full JDK image. Custom runtime images built with `jlink` may omit modules; that is a **runtime composition** issue, not an import syntax issue.
- IDE/Maven/Gradle and annotation processors must support **source/release 25**. If the IDE flags a syntax error on `import module` while JDK 25 CLI compilation succeeds, inspect the **language level** and plugin/compiler versions.

**The only official syntax to remember:**

```java
import module java.base;
```

This statement **may only be placed in the imports section of a Java compilation unit** (at the top of the file, after `package` if present)—never inside a method or inside `module-info.java` as a replacement for a `requires` declaration.

## 3. How Does Module Import Work?

A Java module can **export multiple packages**. An ordinary import like `import java.util.List;` imports a specific type; `import java.util.*;` brings **accessible public top-level types** from **one package** into on-demand lookup. `import module M;` is broader:

1. Brings **public top-level classes and interfaces** from **every package that module `M` exports to the current module** into **on-demand import** scope.
2. Similarly brings in types from modules that the current module **reads by reading `M` through `requires transitive`**.
3. Does not automatically import **static methods/fields** of classes, does not import **non-exported packages**, and does not make `private`/`package-private` types public.
4. Does not alter **module dependencies or readability** of a **named module**: `requires` in `module-info.java` remains the source of truth for the module graph.

Diagram:

```text
Java source:  import module java.base;
                     |
                     v
      java.base exports many packages
                     |
       +-------------+-------------+
       |             |             |
       v             v             v
    java.util   java.util.stream  java.util.function  ...
       |             |             |
       v             v             v
      List         Stream        Function
       \_____________|_____________/
                     |
             Use simple names
          in the same source file
```

### Direct Comparison of Import Forms

| Syntax | Type Name Scope | Automatically Adds `requires` Dependency? | Notes |
|---|---|---|---|
| `import java.util.List;` | One type `List`. | **No.** | Highest clarity when simple names collide. |
| `import java.util.*;` | Accessible types from **package `java.util`**. | No. | Does not bring `java.util.stream.Stream` into scope. |
| `import static java.util.Map.entry;` | Static member `entry` of `Map`. | No. | Module import **does not** replace static imports. |
| `import module java.base;` | Public types in packages exported by `java.base`. | **No.** | Broader than package wildcard; on-demand. |
| `import module java.sql;` | Public types exported by `java.sql` and eligible transitively readable modules. | No. | Same simple name can come from multiple packages. |
| `requires java.sql;` in `module-info.java` | Declares module `M` **reads `java.sql`**. | **Yes.** | Does not bring `Connection`/`Date` into source as simple names. |

**Common confusion:** although the keyword `module` appears in both statements, `import module` is a **Java language import declaration** while `requires` is a **JPMS module declaration**. A source file without a module descriptor can still use `import module java.base;`. Conversely, in a named module project, writing `import module java.sql;` **does not silently update** the module descriptor to read `java.sql`.

## 4. Practice A — From Multiple Explicit Imports to `import module java.base`

**Problem:** count occurrences of each fruit while preserving **first-seen order** so the output is verifiable. The program uses only stable public APIs in `java.base`.

### 4.1. Traditional Version: `FruitCountExplicit.java`

Create the file in a practice directory:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class FruitCountExplicit {
    public static void main(String[] args) {
        Map<String, Long> counts = Stream.of(
                        "apple", "pear", "apple", "melon", "pear")
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        LinkedHashMap::new,
                        Collectors.counting()));

        System.out.println(counts);
        if (!counts.equals(Map.of(
                "apple", 2L, "pear", 2L, "melon", 1L))) {
            throw new AssertionError("Incorrect counts");
        }
    }
}
```

Compile and run:

```bash
javac --release 25 FruitCountExplicit.java
java FruitCountExplicit
```

Expected output:

```text
{apple=2, pear=2, melon=1}
```

**Why `LinkedHashMap`?** Plain `groupingBy` does not guarantee the iteration order of the returned `Map`. Using the `LinkedHashMap::new` factory preserves group encounter order in a **sequential stream**; this is a **data contract** choice unrelated to import syntax. Switching to `parallel()` would require re-analyzing ordering and collector semantics rather than guessing.

### 4.2. Official Java 25 Syntax Version: `FruitCountModule.java`

Keep the logic identical, **replacing only the five import lines** with a single module import:

```java
import module java.base;

public final class FruitCountModule {
    public static void main(String[] args) {
        Map<String, Long> counts = Stream.of(
                        "apple", "pear", "apple", "melon", "pear")
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        LinkedHashMap::new,
                        Collectors.counting()));

        System.out.println(counts);
        if (!counts.equals(Map.of(
                "apple", 2L, "pear", 2L, "melon", 1L))) {
            throw new AssertionError("Incorrect counts");
        }
    }
}
```

Compile and run on **JDK 25+**:

```bash
javac --release 25 FruitCountModule.java
java FruitCountModule
```

Output is **identical to the original version**:

```text
{apple=2, pear=2, melon=1}
```

**What actually changed:** `Map`, `LinkedHashMap`, `Function`, `Collectors`, and `Stream` are now **imported on demand from the exported packages of `java.base`**. It does not alter the algorithm, runtime data, method semantics, or GC. Module import is a **source-level convenience**, not a new "module execution mode".

### 4.3. Practice A Acceptance Checklist

- [ ] `javac --release 25` succeeds on **JDK 25 or a newer JDK supporting release 25**.
- [ ] `--enable-preview` is not enabled at compile or run time.
- [ ] Output is strictly `{apple=2, pear=2, melon=1}`, not an arbitrary `Map` order.
- [ ] Both programs share the **exact same logic**; imports affect only source-level name lookup.
- [ ] Able to explain why `java.base` includes `java.util`, `java.util.function`, and `java.util.stream`.
- [ ] Understand why module import **does not automatically import static members** (`Map.of` must still be called through `Map` or via a separate `import static`).

### 4.4. An Intentional Mistake

If you replace the import with:

```java
import module java.util;
```

the compiler reports an error because **`java.util` is a package name, not a module name**. Likewise:

```java
import java.base.*;
```

is **not equivalent** to `import module java.base;`. `import package.*` applies only to **a single package or type** under traditional wildcard syntax, whereas `import module M;` names a **Java module**.

**Do not use `java.util` package names to guess module names.** Use `java --describe-module java.base`/`java --list-modules` to verify real module names when unsure.

## 5. Practice B — When Is Module Import Enough, and When Are Other Imports Needed?

The goal is to understand the **boundary of "public top-level types"**.

### 5.1. Module Import Is Not Static Import

Example:

```java
import module java.base;

public class StaticMembersDemo {
    public static void main(String[] args) {
        // Map and List are available, but entry() is NOT brought into scope.
        Map.Entry<String, Integer> e = Map.entry("a", 1);
        System.out.println(List.of(e));
    }
}
```

Commands:

```bash
javac --release 25 StaticMembersDemo.java
java StaticMembersDemo
```

Output:

```text
[a=1]
```

To call `entry("a", 1)` without `Map.`, you must add:

```java
import static java.util.Map.entry;
```

**Explanation:** `import module java.base` puts `Map` into type-name scope. It **does not turn** the static factory `Map.entry` or constants like `Integer.MAX_VALUE` into unqualified names. Module import does not replace `import static`.

### 5.2. Nested Types Are Referenced Through Their Enclosing Name

```java
import module java.base;

public class NestedTypesDemo {
    public static void main(String[] args) {
        Map.Entry<String, Integer> pair = Map.entry("key", 9);
        System.out.println(pair.getKey() + "=" + pair.getValue());
    }
}
```

`Map.Entry` is a nested interface accessed **through `Map`**. Do not rely on `import module java.base;` assuming the simple name `Entry` is imported on its own. For a nested type used repeatedly, consider an explicit `import java.util.Map.Entry;`.

### 5.3. Module Import Does Not Force an Application to Become a Named Module

Both `FruitCountModule` and `NestedTypesDemo` **have no `module-info.java`**. They reside in the **unnamed module** when compiled and run on the classpath as exercises. `import module java.base;` is still valid because `java.base` is always part of the baseline module graph and readability.

**Do not turn a project into JPMS solely to use `import module`.** If your goal is simply to cut down imports in an ordinary Java file, this feature already works without `module-info.java`. Add `module-info.java` only when the project genuinely needs explicit module contracts (strong encapsulation, explicit dependencies, services, `jlink`, deployment).

### 5.4. Should You Replace All Imports with `import module java.base`?

**Not necessarily.** Each import style has pros and cons:

| Style | Pros | Cons |
|---|---|---|
| `import java.util.List;` | Clear which type is used, minimizes ambiguity, easy to inspect in IDE/code review. | Verbose when a file uses many packages. |
| `import java.util.*;` | Concise for one package. | Excludes subpackages; can increase ambiguity. |
| `import module java.base;` | One line covers many exported packages; helpful for small apps and samples. | Many simple names enter scope; harder to read dependencies from imports alone. |
| Qualified name `java.util.List` at use site | Independent of imports and self-documenting. | Verbose in complex expressions. |

Let your **codebase style guide** decide rather than rewriting thousands of import lines just to "modernize". The primary benefit is **readability/boilerplate reduction**, not noticeable runtime speedup.

## 6. Practice C — `java.sql`, Transitive Dependencies, and the `Date` Type

**Problem:** an application handles dates as `java.sql.Date`, uses `java.util.List`, and creates a `java.util.logging.Logger`. Observe the reach of **`import module java.sql;`** and resolve the **`Date` name collision**.

### 6.1. Why Is `java.sql` an Instructive Example?

According to the JLS and Oracle Java 25, `import module java.sql;` brings into scope not only public types in `java.sql`, but also types from modules **read because `java.sql` `requires transitive` them**, notably `java.logging` and `java.xml`. As a result, `Logger` can be used without a separate package import once the module graph is properly resolved.

However, both `java.sql` and `java.base` export packages containing a class named **`Date`**:

- `java.sql.Date`: SQL date adapter offering `Date.valueOf(String)`.
- `java.util.Date`: legacy Java date/time class; avoid in modern date/time design where `java.time` fits better.

This is a **pedagogical name ambiguity** example; for new production code, prefer `java.time.LocalDate` and convert to `java.sql.Date` only at the JDBC boundary when required.

### 6.2. Complete Code `SqlImportDemo.java`

```java
import module java.base;
import module java.sql;

// Single-type import explicitly chooses java.sql.Date over java.util.Date.
import java.sql.Date;

public final class SqlImportDemo {
    public static void main(String[] args) {
        List<Date> dates = List.of(
                Date.valueOf("2025-09-16"),
                Date.valueOf("2026-11-29"));

        // Logger is exported by java.logging, read by java.sql
        // via requires transitive.
        Logger logger = Logger.getLogger("practice.module.imports");

        System.out.println("Dates=" + dates);
        System.out.println("Logger=" + logger.getName());

        if (!dates.get(0).toLocalDate()
                .equals(LocalDate.of(2025, 9, 16))) {
            throw new AssertionError("Date conversion mismatch");
        }
    }
}
```

**Note:** The example uses `LocalDate.of`, where `LocalDate` is a `java.time` type exported by `java.base`. `List` comes from `java.util`, `Logger` comes from `java.logging`, and `Date` is selected via single-type import from `java.sql`. No real database connection is opened because this is an **import resolution** lesson, not JDBC connection management.

Run:

```bash
javac --release 25 SqlImportDemo.java
java SqlImportDemo
```

Expected output:

```text
Dates=[2025-09-16, 2026-11-29]
Logger=practice.module.imports
```

### 6.3. What If You Remove `import java.sql.Date;`?

Suppose the program keeps only the two module imports:

```java
import module java.base;
import module java.sql;

public class AmbiguousDate {
    // INTENTIONALLY INVALID: Date could be java.util.Date or java.sql.Date.
    Date date;
}
```

The compiler reports an **ambiguous reference** because simple name `Date` has multiple valid candidates from packages exposed by the module imports. This is a **compile-time ambiguity**, not a runtime classpath or class loader error.

**Three ways to resolve it:**

1. **Single-type import:** add `import java.sql.Date;` as in the main example.
2. **Fully qualified name:** declare `java.sql.Date value;`, avoiding simple `Date`.
3. **Redesign the domain model:** use `java.time.LocalDate` in the business layer and convert to `java.sql.Date` only at the JDBC boundary if needed.

**Do not fix it with `--add-opens` or `--add-exports`**: those are JPMS mechanisms for reflective access and exports; they do not remove type-name ambiguity.

### 6.4. Transitive Imports Do Not Mean "Import Every Related Module"

What `import module M;` exposes depends on **M's exports**, **`requires transitive` declarations**, and **actual readability**. It does **not** bring into scope every type from any module used internally inside M's implementation.

Conceptual example:

```java
module reports.api {
    requires transitive reports.model;
    requires reports.internal;
    exports reports.api;
}
```

This is an **illustrative module descriptor**; the `reports.model`/`reports.internal` modules must exist in a real project. When importing `reports.api` in code with a valid module graph, exported packages of `reports.model` can enter scope thanks to **`requires transitive`**. A plain **`requires reports.internal` does not cause** public types of the internal module to be imported under this rule. And even when a module is read, packages **not exported to the caller** remain hidden.

## 7. Practice D — `List` Collision with `java.desktop` and How to Fix It

This is the classic example used in the Java Language Specification itself: **`java.base` exports `java.util.List`**, while **`java.desktop` exports `java.awt.List`**. Both share the simple name `List`.

### 7.1. Intentionally Triggering the Error to Observe Ambiguity

Create **`AmbiguousList.java`** in your test folder:

```java
import module java.base;
import module java.desktop;

public class AmbiguousList {
    // INTENTIONALLY INVALID: List from java.util or java.awt?
    List<String> values = List.of("a", "b");
}
```

Try compiling:

```bash
javac --release 25 AmbiguousList.java
```

**Expected:** the compiler reports an error similar to `reference to List is ambiguous` (exact text, location, and diagnostic formatting depend on the JDK). Furthermore, `java.awt.List` isn't even a generic type, yet the compiler still has to resolve the name `List` first; **simple-name collision** is the core issue.

**Do not compile intentionally broken files in the same command as valid programs**, as a single compile error will fail the entire build job.

### 7.2. Fixing Properly with a Single-Type Import

Create **`ResolvedList.java`**:

```java
import module java.base;
import module java.desktop;

// Single-type import picks java.util.List when names collide.
import java.util.List;

public final class ResolvedList {
    public static void main(String[] args) {
        List<String> colors = List.of("red", "green", "blue");

        // java.awt.Color is usable without a separate package import.
        Color primary = Color.BLUE;
        System.out.println(colors + " / blue=" + primary.getBlue());
    }
}
```

Compile and run on JDK 25:

```bash
javac --release 25 ResolvedList.java
java ResolvedList
```

Output:

```text
[red, green, blue] / blue=255
```

**Why does it run in a headless environment?** The program opens no AWT window and initializes no GUI toolkit; it only references `java.awt.Color`. Even so, this is a demo of Java SE desktop classes for teaching imports; adding a `java.desktop` dependency to a server microservice just for brevity is not recommended.

### 7.3. Using `import java.util.*;` for Precedence

Under JLS Java 25, a **type-import-on-demand declaration** such as:

```java
import module java.base;
import module java.desktop;
import java.util.*;
```

can **shadow module imports** when `java.util.List` competes with `java.awt.List`. This precedence rule was refined during the JDK 24 preview and is part of the finalized Java 25 contract.

**However, the single-type import `import java.util.List;` expresses intent most clearly** if you only need to disambiguate one type. Do not overuse package wildcards to fix an error when doing so pulls in many unnecessary names.

### 7.4. Another Collision: `Label`

In newer JDKs, `java.base` exports `java.lang.classfile.Label` (an interface in the Class-File API finalized in JDK 24), while `java.desktop` exports `java.awt.Label`. Therefore:

```java
import module java.base;
import module java.desktop;

// INTENTIONALLY INVALID without a corresponding single-type import:
// Label label = new Label("demo");
```

Write `import java.awt.Label;` or qualify `java.awt.Label` in full if actually using AWT, just like with `List`. An import error in Java 25 can appear **when JDK modules expose new public APIs**, even if your own Java code hasn't changed—another reason to run compilation tests after JDK upgrades.

### 7.5. Quick Resolution Rules

| Situation | Approach | Avoid |
|---|---|---|
| Two modules export the same simple type name | Use `import a.b.Type;` or `a.b.Type`. | Assuming the compiler favors whichever import appears first. |
| A type name collides between `java.lang` and a module import | Use deliberate imports or qualified names per JLS rules. | Assuming every `java.lang` name unconditionally beats module imports. |
| Code depends on AWT + `java.base` | Use explicit imports for `List`, `Label` when needed. | Adding every module without checking name collisions. |
| A class lives in a non-exported package | Use a public API alternative or update the module contract if you own it. | Trying to reach package-private classes via module import. |

## 8. Practice E — `import module java.se;` Does Not Mean "Everything Just Works"

### 8.1. `java.se` Is an Aggregator Module

`java.se` is Java SE's **aggregator module**: it does not export packages directly like `java.base` or `java.sql`, but **`requires transitive` the Java SE modules**. Since **JDK 24**, `java.se` also transitively requires `java.base`; thus, **`import module java.se;`** brings public top-level types from **all exported Java SE APIs** into on-demand scope.

This convenience brings **more names that can cause ambiguity**, such as `java.util.List` and `java.awt.List`. When needed, **add explicit single-type imports**.

**Special note:** In a program running in the **unnamed module**, `java.se` **is not a default root module**. According to Oracle Java 25, when using `import module java.se;` in such a program, you need **`--add-modules java.se`** to ensure the module is resolved.

### 8.2. Complete Code `SeImportsDemo.java`

```java
import module java.se;

// java.se imports both java.desktop and java.base, so List can collide.
import java.util.List;

public final class SeImportsDemo {
    public static void main(String[] args) {
        List<LocalDate> dates = List.of(
                LocalDate.of(2025, 9, 16),
                LocalDate.of(2026, 11, 29));

        // Color comes from java.desktop; creates no UI.
        Color primary = Color.BLUE;

        System.out.println("Dates=" + dates);
        System.out.println("Blue=" + primary.getBlue());
    }
}
```

**Build and run (JDK 25):**

```bash
javac --release 25 --add-modules java.se SeImportsDemo.java
java --add-modules java.se SeImportsDemo
```

Expected:

```text
Dates=[2025-09-16, 2026-11-29]
Blue=255
```

**Three things to keep distinct:**

1. `--add-modules java.se` participates in **module resolution** for an unnamed-module program; `import module java.se;` is merely an **import declaration in source**.
2. `java.se` represents **Java SE modules**, not **every module present in the JDK** such as `jdk.incubator.vector` or third-party libraries.
3. `java.se` is handy for small programs, but **too broad** for large codebases: if you only need `java.base` or `java.sql`, importing the specific module cuts collision risk and clarifies intent.

### 8.3. Negative Test

Try omitting `--add-modules java.se` at compile or run time in an unnamed-module environment. You may hit a **module visibility/resolution problem**, especially when the compiler/runtime resolves only default root modules. **Do not "fix" it with `--enable-preview`**: this is a **module graph** issue, not JEP 511 being in preview.

**Build tool note:** With Maven/Gradle or custom JDK images, configure the corresponding **compiler args**, **runtime args**, and **distributed JDK modules**. A passing local test on a full JDK does not guarantee a stripped-down `jlink` runtime still includes `java.se` or `java.desktop`.

## 9. Practice F — A Real JPMS Project with `module-info.java`

We have used `import module` in programs without a module descriptor. Now let's build a **named module** to prove that `import` and `requires` perform **two separate roles**.

### 9.1. Project Structure

```text
named-project/
  src/
    tutorial.report/
      module-info.java
      tutorial/
        report/
          ReportApp.java
  out/                         # created by javac
```

Module `tutorial.report` needs the public SQL API, so its descriptor must declare **`requires java.sql;`**. You do not write `requires java.base;` because every named module reads `java.base` implicitly by Java's rules.

### 9.2. `src/tutorial.report/module-info.java`

```java
module tutorial.report {
    requires java.sql;
}
```

**Note:** There is no `import module java.sql;` in the descriptor because the descriptor's job is to **declare dependencies**. Even if an import declaration is placed in a modular compilation unit per JLS rules, it **does not replace** `requires java.sql;`.

### 9.3. `src/tutorial.report/tutorial/report/ReportApp.java`

```java
package tutorial.report;

import module java.base;
import module java.sql;
import java.sql.Date;

public final class ReportApp {
    public static void main(String[] args) {
        List<Date> dates = List.of(Date.valueOf("2025-09-16"));
        Logger logger = Logger.getLogger("tutorial.report");

        System.out.println("Report=" + dates.get(0));
        System.out.println("Logger=" + logger.getName());
    }
}
```

Analysis:

- `List` comes from the exported package `java.util` of module `java.base`.
- `Date` is **explicitly selected** from `java.sql` via single-type import to avoid colliding with `java.util.Date`.
- `Logger` comes from module `java.logging`, which `java.sql` **`requires transitive`**, so it remains accessible when the module graph is valid.
- No actual database connection or credentials are used; `Date.valueOf` simply verifies type visibility.

### 9.4. Compiling and Running the Named Module

From inside **`named-project`**, run:

```bash
javac --release 25 --module-source-path src -d out -m tutorial.report
java --module-path out -m tutorial.report/tutorial.report.ReportApp
```

Result:

```text
Report=2025-09-16
Logger=tutorial.report
```

You can inspect the descriptor from the compiled module:

```bash
java --module-path out --describe-module tutorial.report
```

From the output, verify that `tutorial.report` **requires `java.sql`** and the module graph resolved as expected. `java.logging` may not appear as a direct `requires` of `tutorial.report`; that illustrates the **difference between direct declaration and readability via `requires transitive`**.

### 9.5. Intentionally Removing `requires java.sql;`

Change the descriptor to:

```java
module tutorial.report {
}
```

while keeping `import module java.sql;` and the SQL types in `ReportApp.java`. Recompile:

```bash
javac --release 25 --module-source-path src -d out -m tutorial.report
```

**Expected:** the compiler rejects it because the named module **does not read `java.sql`**. `import module java.sql;` **does not silently add `requires java.sql`**. This is the most important test for separating **source import** from **JPMS dependency declaration**.

Restore `requires java.sql;` and recompile from valid source before continuing.

### 9.6. When to Use `requires transitive`?

If you build a library `tutorial.api` with a public method returning a type from another module (such as `java.sql.Connection`), declaring `requires transitive java.sql;` may be necessary so **client modules can read the type in the public API**, depending on the library contract. However, **do not enable `transitive` casually** just to import something. That decision changes the **module's readability contract**, not merely the number of import lines in source files.

**Security note:** `requires` does not override `exports`/`opens`. If a package is not exported to the caller, `import module` grants no access; `--add-exports`/`--add-opens` are not normal fixes for "shortening imports" on an internal API.

## 10. Practice G — Compact Source Files in JDK 25 Already Import `java.base` Implicitly

**A JDK 25 feature (JEP 512):** in a **compact source file with an instance main method**, the compiler automatically treats the source as if it has an **on-demand module import of `java.base`**. Therefore, `List`, `Map`, and `Stream` can be used without writing an explicit `import module java.base;`.

### 10.1. Example `CompactModuleDemo.java`

```java
void main() {
    List<String> words = List.of("java", "module", "imports");
    Map<String, Integer> sizes = Map.of(
            "java", 4, "module", 6, "imports", 7);

    System.out.println(words);
    System.out.println(sizes.get("module"));
}
```

From the directory containing the file, run with **JDK 25+**:

```bash
java CompactModuleDemo.java
```

Output:

```text
[java, module, imports]
6
```

**What is happening?** `void main()` is not enclosed in an author-named `class`; this is a **compact source file**, finalized in Java 25. The Java compiler treats `import module java.base;` as **implicit** in a compact compilation unit. This behavior belongs to **this source form**, and does not mean every ordinary Java class implicitly imports all of `java.base`.

### 10.2. Contrasting with Ordinary Source

File **`OrdinaryClass.java`**:

```java
public class OrdinaryClass {
    public static void main(String[] args) {
        // INTENTIONALLY INVALID without an import: List has no automatic simple name
        // List<String> names = List.of("a");
        System.out.println("Ordinary class");
    }
}
```

To use `List` in an ordinary source file, you must add one of:

```java
import java.util.List;
```

or:

```java
import module java.base;
```

**Do not confuse "finalized module imports" with "finalized compact sources"**: both became official in JDK 25, but they are separate JEPs. When learning `import module`, use an **ordinary class** like `FruitCountModule` to clearly see the effect of the syntax; compact sources already have an implicit `java.base` import, so they cannot demonstrate that the import statement is required.

### 10.3. When to Use Compact Sources?

They fit introductory lessons, quick prototypes, and small documentation examples. For larger systems with package APIs, tests, dependency injection, modular builds, and deployment, ordinary classes or named modules generally express architecture more clearly. **Do not treat compact sources as a "replacement" for every Java application**, nor assume they automatically read modules beyond `java.base`.

## 11. Common Errors and Diagnostics

| Symptom | Common Cause | How to Check / Fix |
|---|---|---|
| `class, interface, enum, or record expected` near `import module` | Import placed inside a method/class or wrong source position. | Place `import module M;` at the top of the compilation unit, after `package`. |
| `not a statement` / syntax error on `import module` | Compiler/source level too old (e.g., JDK 21 or `--release 21`). | Use JDK 25+ with `--release 25`; align the IDE language level. |
| `module not found` when importing `java.util` | `java.util` is a **package**, not a module. | Use `import java.util.*;` or `import module java.base;`. |
| `module not found: java.se` or module not resolved in unnamed module | `java.se` is not in the default root module set. | Pass `--add-modules java.se` to the compiler and launcher. |
| `reference to List is ambiguous` | Both `java.util.List` and `java.awt.List` are imported via modules. | Add `import java.util.List;` or write `java.util.List` in full. |
| `reference to Date is ambiguous` | `java.sql.Date` and `java.util.Date`. | Explicit `import java.sql.Date;` or switch to `java.time.LocalDate`. |
| `reference to Label is ambiguous` | `java.lang.classfile.Label` and `java.awt.Label`. | Explicitly specify `java.awt.Label` or a single-type import. |
| `package is not visible` / module does not read package | `module-info.java` lacks `requires` or package is not exported. | Fix the module graph/public API, not just the import syntax. |
| `cannot find symbol: entry` | `import module java.base` does not import static method `Map.entry`. | Write `Map.entry(...)` or add `import static java.util.Map.entry;`. |
| `cannot find symbol: Entry` | Nested interface does not get a simple name via module import. | Write `Map.Entry` or import `java.util.Map.Entry`. |
| Running on a minimal JRE/image fails with missing module/class | `jlink` runtime omits a needed module or version mismatches. | Check `java --list-modules`, dependency graph, and include required modules in the image. |
| CI build reports `invalid source release: 25` | `javac` is too old. | Check `javac -version`, JDK toolchain, and Maven/Gradle compiler plugin. |
| Works locally, fails on server | Server runs an older runtime than target class files or has a different module graph. | Pin the matching Java runtime, log versions/launcher args, and run integration tests. |
| `java --add-modules java.se` has no effect | Compile step did not resolve `java.se` or the JDK image lacks the module. | Align compile/run flags and verify module presence in the image. |

### 11.1. Self-Verifying with `java --describe-module`

```bash
java --list-modules
java --describe-module java.base
java --describe-module java.sql
java --describe-module java.se
```

Look for:

- **`exports`**: packages exposed publicly by the module.
- **`requires transitive`**: source of transitive readability/imports.
- **`uses`/`provides`**: service mechanisms, **not** a list of types for which module import automatically creates static values.

**Do not parse this output as a stable machine-readable contract** if writing build automation. For architectural decisions, read module descriptors and Javadoc/JLS; for automation, use the Java module APIs when needed.

### 11.2. `import module` Does Not Change Runtime Behavior

If two source files differ only in their imports and make the exact same API calls, runtime results and behavior **normally do not change**. When upgrading a JDK and observing performance or memory differences, examine what changed in the compiler, runtime, dependencies, GC, JIT, or modules rather than attributing every difference to the `import module` keyword.

**Diagnostic rule:** separate **compile errors** about simple names and visibility from **runtime errors** about class files, missing modules, class loading, and deployment.

### 11.3. Java 23 Preview Compilation Is No Longer Needed

Tutorials from 2024 may show:

```text
# Historical context only — JDK 23 preview:
javac --enable-preview --release 23 Demo.java
java --enable-preview Demo
```

**Do not copy this mechanically** for JDK 25/27. `import module` is final, so the command for stable source is:

```bash
javac --release 25 FruitCountModule.java
java FruitCountModule
```

If a project uses **another preview API**, clearly document why `--enable-preview` is enabled and compile against the **current JDK's preview**; it is not because of module imports.

### 11.4. What Not to Do as a "Quick Fix"

- Do not add `--add-exports java.base/jdk.internal...=ALL-UNNAMED` to reach internal APIs just because a module import fails.
- Do not mix classes compiled for Java 25 into a JDK 21 runtime while tweaking `--source`/`--target` only at launch.
- Do not flip `requires` to `requires transitive` to solve a `List` collision—that widens the **dependency contract** without resolving ambiguous imports.
- Do not "import every module for convenience" in a server application: source becomes harder to read and runtime images may grow unnecessarily.
- Do not assume `import module java.se` means `open module` or automatically grants native/reflective access.

## 12. Build and CI Workflow for Java 25+ Projects

### 12.1. Checking the Toolchain Before Running Exercises

Before running the `*.java` files in your practice directory:

```bash
java -version
javac -version
java --list-modules
```

In real projects, **pin the JDK vendor/build and major version** in your Maven/Gradle/CI agent toolchain configuration rather than relying on whatever `java` happens to sit on `PATH`. This prevents situations where a developer's machine compiles Java 25 while a build agent runs JDK 21.

### 12.2. Minimal Compile Commands per Exercise

**Practice A/B — ordinary classpath programs:**

```bash
javac --release 25 FruitCountExplicit.java
javac --release 25 FruitCountModule.java
javac --release 25 StaticMembersDemo.java
javac --release 25 NestedTypesDemo.java

java FruitCountExplicit
java FruitCountModule
java StaticMembersDemo
java NestedTypesDemo
```

**Practice C/D — SQL and resolved ambiguity:**

```bash
javac --release 25 SqlImportDemo.java
javac --release 25 ResolvedList.java
java SqlImportDemo
java ResolvedList
```

**Practice E — `java.se` root resolution:**

```bash
javac --release 25 --add-modules java.se SeImportsDemo.java
java --add-modules java.se SeImportsDemo
```

**Practice F — named module:**

```bash
# Run inside the named-project/ directory.
javac --release 25 --module-source-path src -d out -m tutorial.report
java --module-path out -m tutorial.report/tutorial.report.ReportApp
```

**Practice G — compact source:**

```bash
java CompactModuleDemo.java
```

**Note:** These commands illustrate **individual groups of source files created separately by the learner**. If all files sit in the same directory, **do not** run `javac *.java` because intentionally broken files like `AmbiguousList.java` and `AmbiguousDate.java` will fail compilation. Compile specific files or separate `positive-tests` and `negative-tests`.

### 12.3. Testing on JDK 25 and JDK 27

Minimal matrix:

| Job | Compiler | Target | Runtime | Condition |
|---|---|---|---|---|
| **Baseline LTS** | JDK 25 | `--release 25` | JDK 25 | Practices A–G succeed, no preview flags. |
| **Backward-target on newer JDK** | JDK 27 | `--release 25` | JDK 25 or 27 per test environment | Source uses only public Java 25 syntax/APIs; checks binary compatibility and behavior. |
| **Java 27 baseline** | JDK 27 | `--release 27` | JDK 27 | Syntax remains standard; catches name collisions introduced by newer APIs. |
| **Negative tests** | JDK 25/27 | Appropriate release | Do not run | Compiling intentionally broken files **must fail with the expected error kind**, not be misread as an unexpected regression. |
| **Minimal module image** | JDK 25/27 | Project target | Dedicated bundled runtime | Required modules actually exist in the runtime image; compile-only passes are insufficient. |

**Do not enable `--enable-preview` merely to support `import module`.** If a system turns on preview for **another** feature—such as Structured Concurrency in preview on JDK 27—explicitly document that feature in the build policy rather than attributing the preview flag to finalized JEP 511.

### 12.4. Maven/Gradle: Policy Over a "Magic" Command

In a Maven project, the property:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

sets the Java release target **provided the Maven Compiler Plugin and JDK toolchain are compatible**. With Gradle, configure a **Java toolchain** specifying Java 25 along with matching compiler options. When building **named modules**, configure module path, source sets, and outputs accordingly; **do not** assume changing a single property automatically makes JPMS work.

**Do not set `sourceCompatibility = 23` and expect `import module` to be final**: that syntax was in preview in 23 and finalized in 25. Pick a source/release and runtime matching the support floor the product commits to.

### 12.5. Checks for Safe Releases

**CI should verify:**

- [ ] `javac` uses JDK 25 or a build matching the target; IDE and compiler plugins recognize module import syntax.
- [ ] `--enable-preview` is not accidentally enabled solely for module imports.
- [ ] All source files using `import module` declare a **minimum Java version of 25** when finalized syntax is required.
- [ ] **Ambiguous import** cases are tested, with explicit type imports added where necessary.
- [ ] Named modules declare `requires` matching the dependency graph rather than relying solely on source imports.
- [ ] Module resolution flags (`--add-modules java.se` where genuinely required) match across compiler and runtime.
- [ ] The runtime image/container provides all modules needed by the app (e.g., `java.sql`/`java.desktop`) without assuming every JDK module is present.
- [ ] No uncontrolled `--add-opens`/`--add-exports` or `ALL-UNNAMED` workarounds are added to "fix" syntax.
- [ ] Third-party modules have pinned versions, with regression tests covering exports, service providers, and automatic module names.
- [ ] Integration tests verify startup and the module graph after JDK upgrades, not just isolated `javac` runs.

## 13. Positive / Intentional Negative Test Matrix

A **good module-import lab** needs **two test groups**:

1. **Positive tests:** programs compile and run with deterministic output.
2. **Negative tests:** programs **intentionally trigger compile errors**, and learners explain **why**.

| Test | File / Action | Expected Result | Lesson Learned |
|---|---|---|---|
| **P1** | `FruitCountExplicit` and `FruitCountModule` | Same `{apple=2, pear=2, melon=1}` | One module import replaces multiple type imports without changing logic. |
| **P2** | `StaticMembersDemo` | `[a=1]` | `Map.entry` is not automatically static-imported. |
| **P3** | `NestedTypesDemo` | `key=9` | Use `Map.Entry` for nested types. |
| **P4** | `SqlImportDemo` | Two lines for dates/logger match | `java.sql` module and transitively readable exports. |
| **P5** | `ResolvedList` | List + `blue=255` | Explicit import resolves `java.awt.List` vs `java.util.List`. |
| **P6** | `SeImportsDemo` with flags | Dates + `Blue=255` | `java.se` and module resolution. |
| **P7** | `ReportApp` in `tutorial.report` | Report/logger output matches | `requires` and `import module` are distinct. |
| **P8** | `CompactModuleDemo` | `[java, module, imports]` then `6` | Compact source implicitly imports `java.base`. |
| **N1** | `import module java.util;` | **Compile fails** | Package is not a module. |
| **N2** | `AmbiguousDate.java` | Compile fails due to simple name `Date` collision. | Explicit type import or qualified name. |
| **N3** | `AmbiguousList.java` | Compile fails due to simple name `List` collision. | Multi-module imports increase ambiguity. |
| **N4** | Remove `requires java.sql;` in named module | Compile fails | A named module must **read the module**. |
| **N5** | Build final syntax with `--release 21` | Compile fails | Release target is older than JDK 25 finalized syntax. |
| **N6** | Omit resolving `java.se` in unnamed module | May fail because module is not in default roots. | `--add-modules` and `import` have separate responsibilities. |

### Criteria to Pass the Exercise

Learners must **not only make programs print the expected output**, but also:

- Identify the **module and package origin** of `Map`, `Logger`, `Color`, `Date`, and `LocalDate`.
- Show that a **source-level import** grants no extra access to internal packages.
- Prove that **`requires java.sql` in a named module** is necessary by removing and restoring it in the descriptor.
- Explain the differences among **module import**, **package wildcard**, and **static import**.
- Classify errors into **name ambiguity**, **module readability**, **missing module image**, and **Java source level**.
- Pick an import style suited to the codebase rather than claiming "module imports are always better than explicit imports".

### Additional Checks for Multi-JDK Environments

If a team still supports a **Java 21 runtime** while wanting to use Java 25 source, there are three practical options:

1. Keep the `--release 21` source target and **avoid `import module`** in code that must run on Java 21.
2. Raise the module/product's minimum runtime to **JDK 25**, updating deployment docs and CI tests.
3. Split release-specific source sets/artifacts if multiple baselines are truly required, with tests **for each artifact**.

**Do not** merely run a bytecode rewriter to downgrade the class-file major version: syntax and API compatibility also involve language semantics and compiler checks. Choose the right release target from the outset.

## 14. Self-Guided Exercises: From Basics to Real-World Scenarios

### Exercise 1 — Shortening Imports While Preserving Behavior

Given source:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ExerciseOne {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
                List.of("An", "Binh", "Chi"));
        Map<Integer, List<String>> byLength = names.stream()
                .collect(Collectors.groupingBy(String::length));
        System.out.println(byLength.get(3).contains("Chi"));
    }
}
```

**Task:** replace the import statements with **`import module java.base;`**, without editing the class body. Predict the output, compile with `--release 25`, and explain why `List`, `Map`, `ArrayList`, and `Collectors` remain usable.

**Answer:** replace the five import lines with:

```java
import module java.base;
```

The program prints `true` because `"Chi"` has length 3. `Stream` in the original source was imported without ever being referenced by simple type name inside the method; **removing unused imports** in the original version is also a separate readability improvement. Module import does not make the program run faster just by reducing line count.

### Exercise 2 — Redesigning to Avoid Ambiguity

A program imports:

```java
import module java.base;
import module java.desktop;
```

and needs both `java.util.List` (collection) and `java.awt.List` (UI widget).

**Task:** choose the least error-prone way to write the source, especially across refactors.

**Recommended answer:** select one type with a single-type import `import java.util.List;`, and write the AWT type in full as **`java.awt.List`** where needed. Or use **fully qualified names for both** if the file is particularly prone to confusion. Do not try to give both types the same simple name `List` in the same scope—Java has no alias syntax like `import x as y` found in some other languages.

### Exercise 3 — Explaining the Meaning of Transitive Imports

You have:

```java
import module java.sql;
```

**Question:** why can `Logger` be accessed without writing `import java.util.logging.Logger;`? Is it true that every class in module `java.logging` is imported regardless of package visibility?

**Answer:** `java.sql` declares **`requires transitive java.logging`**; module import can bring **public top-level types from exported packages** of transitively read modules into lookup scope. It does **not** bypass `exports`, qualified exports, or Java visibility rules.

### Exercise 4 — Unnamed and Named Modules

Take a classpath file `Demo.java` containing `import module java.sql;`. Then move it into a **named module `demo.app`** with `module-info.java`.

**Task:** add the required declaration so the code continues to use `java.sql.Connection`. Explain why compilation fails without it.

**Answer:**

```java
module demo.app {
    requires java.sql;
}
```

`import module java.sql;` in source **does not replace** `requires java.sql;`. For classpath/unnamed modules, many standard JDK modules are already resolved via default roots; a named module, however, requires an **explicit readable dependency** under JPMS.

### Exercise 5 — Is `java.se` Too Convenient?

Try:

```java
import module java.se;
```

**Question:** why does an unnamed-module program need `--add-modules java.se` at compile/run time per the instructions? Why might ambiguity appear even if the code originally compiled with `import module java.base;`?

**Answer:** `java.se` is an **aggregator** that is not a default root for the unnamed module; `--add-modules java.se` resolves it. `java.se` pulls in exported packages from many Java SE modules—including desktop and SQL—causing simple types like `List` and `Date` to collide. If you want fewer imports and clearer scope, import narrower modules.

### Exercise 6 — Writing a Useful Negative Test

In a separate folder, create:

```java
import module java.base;
import module java.desktop;

public class FailingImport {
    List<String> values;
}
```

**Task:** verify that `javac --release 25 FailingImport.java` is rejected because `List` is ambiguous. Add `import java.util.List;`, recompile, and verify compilation passes. Then change the field to `java.awt.List values;` to see how a **qualified type name** solves the issue differently from an import.

**Do not** leave intentionally broken files in the main source set of a real project or mixed with release deliverables.

### Exercise 7 — Integrating Module Import into a Version-Policy Pipeline

An enterprise library still supports **Java 21 LTS**, yet a team proposes `import module java.base;` to cut 20 import lines in a file.

**The right decision is not an automatic "yes".** Draft a plan:

- If Java 21 support must remain: keep compatible explicit imports / `package.*`, and do not use finalized Java 25 syntax.
- If upgrading the baseline to Java 25: update the minimum runtime, compiler toolchain, CI test matrix, and migration documentation.
- If testing beforehand: create a branch/sandbox on JDK 25 to verify source and API compatibility without forcing the entire product onto a newer JDK purely for style.

**Exercise takeaway:** syntactic convenience is one factor, not a substitute for compatibility and supported-runtime requirements.

## 15. Review Questions and Short Answers

### 15.1. Questions

1. In which Java release did `import module` first appear, and in which release did it become final?
2. Does JDK 25 require `--enable-preview` for `import module java.base;`?
3. How does `import module java.base;` differ in scope from `import java.util.*;`?
4. Why can `import module java.sql;` bring types from `java.logging` into scope?
5. Does `import module M;` automatically add `requires M;` to `module-info.java`?
6. Does module import import `private` classes or non-exported packages?
7. Does module import import static members so you can call `entry()` directly instead of `Map.entry()`?
8. Why is `Map.Entry` still typically written via `Map.` even with a module import?
9. Why is `List` ambiguous when both `java.base` and `java.desktop` are imported?
10. Can `import java.util.List;` resolve an ambiguity caused by module imports?
11. Can `import java.util.*;` shadow a module import under JLS Java 25?
12. Do `java.sql.Date` and `java.util.Date` share the same simple name? Which type should be used for a pure-date business domain?
13. Does `import module java.se;` include the exported APIs of `java.base`?
14. Why does an unnamed module need attention to `--add-modules java.se`?
15. Does `java.se` guarantee importing incubator modules like `jdk.incubator.vector`?
16. Does a compact source file with `void main()` on JDK 25 need an explicit `import module java.base;`?
17. Does an ordinary class receive an implicit module import of `java.base` like a compact file?
18. In a named module, what must be declared in the descriptor to use `java.sql.Connection`?
19. When encountering a syntax error on `import module` on JDK 25, which version settings should you inspect?
20. If a project must run on Java 21, can you pass `--release 25` to get the finalized syntax and still run on 21?
21. Does `import module java.desktop;` automatically give every Java program a GUI?
22. Why shouldn't you use `--add-exports` to fix an ambiguous simple name `List` error?
23. Should every explicit import be replaced with module imports in a public library?
24. When upgrading from JDK 25 to JDK 27, why are compilation tests still needed even though the import syntax is final?

### 15.2. Guiding Answers

| Group | Answer |
|---|---|
| **1–3** | JDK 23 preview **JEP 476**, JDK 25 **final JEP 511**; no preview flag needed; `java.base` covers multiple exported packages. |
| **4–6** | `requires transitive` propagates readability across modules; only public types in exported packages; `import` does not replace `requires`. |
| **7–8** | Static members and nested simple types are not auto-imported; write `Map.entry`, `Map.Entry`, or add appropriate explicit imports. |
| **9–11** | `java.awt.List` vs `java.util.List`; single-type import takes clear precedence; package on-demand shadows per JLS. |
| **12–15** | `Date` collides, domain should prefer `java.time.LocalDate`; `java.se` aggregator needs root resolution in unnamed modules and excludes incubator/arbitrary JDK modules. |
| **16–18** | Compact files have implicit `import module java.base`; ordinary classes do not; named modules need `requires java.sql;`. |
| **19–21** | Check `javac`/JDK source level and release; Java 25 class files do not run on Java 21; importing does not initialize a GUI. |
| **22–24** | Ambiguity is name lookup, not exports; weigh style and minimum runtime; newer JDKs may add public names that introduce new ambiguities. |

### 15.3. Key Terms to Remember

| Term | Brief Explanation |
|---|---|
| **Compilation unit** | A Java source unit that may contain a package declaration, imports, and type/module declarations. |
| **Module** | A group of packages with a descriptor, dependencies, and exports—the unit of JPMS. |
| **Exported package** | A package exposed by a module to external code according to its export policy. |
| **Single-module-import** | `import module M;`, importing public top-level types from exported packages on demand. |
| **On-demand import** | Makes type names available to lookup when referenced; does not load all classes at startup. |
| **Readability** | Module `A` is permitted to read public APIs exported from module `B` per the module graph. |
| **`requires transitive`** | A public module dependency causing modules that read the current module to also read that dependency transitively. |
| **Unnamed module** | The implicit module for code running on the classpath without a named module descriptor. |
| **Named module** | A module with an explicit identity and `module-info.java` descriptor, run on the module path. |
| **Shadowing** | A higher-precedence import or declaration hiding a name imported on demand from another context. |
| **Ambiguous reference** | The compiler cannot pick a single type among multiple candidates sharing a simple name. |
| **`--release`** | Selects source language, APIs, and class-file target corresponding to a Java version. |
| **`--add-modules`** | Adjusts root modules so module resolution includes additional required modules. |

## 16. Official Documentation and Summary

### 16.1. JEPs and Release Status

- [OpenJDK — JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476): **JDK 23**, introduced `import module M;` to reduce imports across packages of a module.
- [OpenJDK — JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): **JDK 24**, refined precedence of type-import-on-demand over module import and `java.se`'s transitive dependency on `java.base`.
- [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): **JDK 25**, finalized the feature, removing the need for `--enable-preview`.
- [Oracle — Java Language Changes, JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms module imports are **permanent** in Java 25 after two preview rounds.
- [Oracle — Java Language Changes, JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): inherited status of language features in modern Java.

### 16.2. Import Guides and Java Language Specification

- [Oracle — Module Import Declarations, JDK 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): primary practical reference; illustrates `java.base`, `java.sql`, `List`/`Label` ambiguity, shadowing, `java.se`, and `--add-modules`.
- [Oracle — Module Import Declarations, JDK 26](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html): cross-reference for identical usage after JDK 25.
- [JLS Java SE 25 — `7.5.5 Single-Module-Import Declarations`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): formal definition of public top-level types, exports, readability, `requires transitive`, name collisions, and examples.
- [JLS Java SE 25 — `7.7 Module Declarations`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): distinguishes `requires`, `requires transitive`, and module exports.
- [Oracle — Compact Source Files and Instance Main Methods, JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact source files implicitly `import module java.base;` since JDK 25 (JEP 512).
- [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): rationale for implicit module import in introductory programs.

### 16.3. Tooling and the Module Graph

- [Oracle — `javac` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--module-source-path`, `--add-modules`, and how the compiler restricts APIs by target.
- [Oracle — `java` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `-m`, `--add-modules`, `--list-modules`, `--describe-module`.
- [Oracle — Module System, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): runtime APIs for inspecting module descriptors and resolution.
- [Oracle — `java.sql` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/module-summary.html): exported SQL APIs and transitive requires to related modules.
- [Oracle — `java.se` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.se/module-summary.html): Java SE aggregator module and transitive dependencies.
- [Oracle — `java.base` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html): `java.util`, `java.util.function`, `java.util.stream`, and core APIs.
- [Oracle — `java.desktop` Module, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/module-summary.html): why `java.awt.List`/`Label` can compete with names from `java.base`.

### 16.4. Summary in Four Principles

**One — Pick the right JDK:** Java 23 introduced the preview idea, but **JDK 25 LTS/27 provides official `import module`**. Current examples use `javac --release 25` and the matching `java` command, **with no preview flags**.

**Two — Importing is not permission:** `import module M;` enables lookup of **public top-level types from exported packages**; it does not expose private APIs, expand reflective/native access, or generate `requires M;` in a JPMS descriptor.

**Three — Broader scope requires tighter name control:** `import module java.base;` can replace several imports in small examples; `java.sql` brings in exported transitive types; `java.se` is even broader and may require `--add-modules java.se`. When `List`, `Date`, or `Label` collide, use **single-type imports or qualified names** instead of carelessly changing the module graph.

**Four — Verify the entire build chain:** finalized source syntax does not guarantee a complete runtime image, readable named-module dependencies, or conflict-free imports. Include **positive/negative compiler tests, named-module integration tests, and a clear minimum-runtime policy** before shipping changes to production.

**Expected outcome after this lesson:** learners can replace explicit imports with `import module java.base;` in Java 25 programs, diagnose name collisions, build a named module with proper `requires`, use `java.se` deliberately, and accurately explain how **official syntax** differs from **module resolution mechanics**.
