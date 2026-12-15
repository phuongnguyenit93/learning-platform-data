# Combining Module Import with Single-Type, Package, and Static Imports

In Java 25, a source file can use `import module java.base;` to access public types exported by multiple packages of the `java.base` module. Yet when the same file also contains `import java.util.List;`, `import java.awt.*;`, or `import static java.util.Map.entry;`, how will the Java compiler resolve the name `List` or the call `entry(...)`? The most important part of using **module import** in real-world projects is not merely shortening import lines, but **properly combining import kinds and controlling name collisions**.

This lesson belongs to the **Module import** chapter of the **JAVA_VERSION_JAVA25** module. Following the modern Java 25 learning focus, the content centers on **JEP 511 — Module Import Declarations**, which became an **official (final/permanent)** feature of Java 25, together with import syntaxes still used in Java today: single-type imports, package imports, and static imports. We also distinguish file-level imports from `requires` declarations in the Java Platform Module System (JPMS), practice resolving name collisions, and establish maintainable import selection rules.

> **Currency note:** All examples using module import here target **Java 25 final**, without using older preview syntax or deprecated features. `import module M;` does not require `--enable-preview`. If a project still compiles with `--release 21`, this feature is unavailable at that source level, even if the actual runtime is Java 25.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Write the exact syntax for all **five kinds of import declarations** in Java 25.
2. Explain why `import module java.base;` can supply types from `java.util`, `java.util.function`, and `java.util.stream` simultaneously.
3. Combine module import with a **single-type import** to pinpoint a specific type when name collisions occur.
4. Use **type-import-on-demand** (`package.*`) to select a group of types from one package instead of colliding names brought in by multiple modules.
5. Use **single-static imports** and **static-import-on-demand** for static methods, fields, constants, or nested types; understand that module import does not automatically import static methods.
6. Analyze a program failing due to `java.awt.List` and `java.util.List`, then fix it intentionally in two ways.
7. Distinguish ***bringing a name into scope*** from ***reading a module and accessing a package***.
8. Choose readable imports for large codebases, tests, and single-file utilities; avoid unnecessary import widening.

## 2. Comparison Table of the Five Import Kinds in Java 25

Java Language Specification 25 distinguishes five forms of import declarations. All five can appear in **the same compilation unit** when appropriate.

| Kind | Syntax | What Is Brought into Lookup Scope | Scenario |
|---|---|---|---|
| **Single-type** | `import java.util.List;` | One class/interface with the specified canonical name | Prefer `java.util.List` when another `List` exists |
| **Type-import-on-demand** | `import java.util.*;` | Accessible matching types in *package* `java.util` | Using multiple types from a single package |
| **Single-static** | `import static java.lang.Math.max;` | Static member named `max` from `Math` | Call `max(…)` without `Math.` |
| **Static-import-on-demand** | `import static java.lang.Math.*;` | Accessible static members of `Math` | Using multiple related static constants/methods |
| **Single-module** | `import module java.base;` | Public top-level types in packages exported by the module and modules read through applicable transitive relations | Using APIs spanning multiple packages of the same module |

**Watch the terminology:** the `module` keyword appears inside `import module ...;`. It differs from `import some.package.*;`, and differs further from `requires M;` placed inside `module-info.java`.

A selection flowchart:

```mermaid
flowchart TD
    A["Need a name in Java source"] --> B{"Is the target a type or a static member?"}
    B -- "Static member" --> C["import static Type.member;<br/>or Type.*"]
    B -- "Type" --> D{"Desired scope?"}
    D -- "One specific type" --> E["import package.Type;"]
    D -- "Types in one package" --> F["import package.*;"]
    D -- "Exported packages of a module" --> G["import module M;"]
    G --> H{"Type name collision?"}
    H -- "Yes" --> I["Select via single-type import,<br/>package-on-demand, or fully qualified name"]
    H -- "No" --> J["Use simple name normally"]
```

There is no rule that “module import is always better than single-type import.” They are different tools that can complement or replace one another depending on clarity.

## 3. Runtime Environment: Official JDK 25

Before trying the examples, verify the compiler and runtime:

```bash
java -version
javac -version
```

You need JDK 25 (or a newer release still supporting this syntax) and the matching compiler source level. For this lesson, pin **`--release 25`** so all results match Java 25:

```bash
javac --release 25 CombinedImports.java
java CombinedImports
```

A single-file program can also run via the Java source launcher:

```bash
java CombinedImports.java
```

**Do not add `--enable-preview`** for JEP 511 in Java 25. If an IDE still uses an older language level, it may flag errors on `import module` even though `java -version` in the terminal shows Java 25. Update both the JDK used by the IDE/Gradle/Maven and the compiler target.

Examples with different names are treated as **independent files**. Do not paste all snippets into a single file: some examples intentionally demonstrate compile errors to teach conflict resolution.

## 4. Understanding `import module java.base;` Before Combining

`java.base` exports many core packages, including `java.lang`, `java.util`, `java.util.function`, `java.util.stream`, `java.time`, and `java.io`. Instead of importing each type individually:

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class TraditionalImports {
    public static void main(String[] args) {
        List<String> colors = List.of("red", "blue");

        Map<String, Integer> lengths = colors.stream()
                .collect(Collectors.toMap(
                        Function.identity(), String::length));

        System.out.println(lengths);
    }
}
```

You can use one module import:

```java
// File: BaseImports.java
import module java.base;

public class BaseImports {
    public static void main(String[] args) {
        List<String> colors = List.of("red", "blue");

        Map<String, Integer> lengths = colors.stream()
                .collect(Collectors.toMap(
                        Function.identity(), String::length));

        System.out.println(lengths);
    }
}
```

`List`, `Map`, `Function`, and `Collectors` are all accessible because their containing packages are exported by `java.base`. The output is a map with two entries, such as `{red=3, blue=4}`; do not rely on map display order when the program specifies no ordering.

### 4.1. Imports do not create objects or “load the whole library”

Module import **places type names into on-demand lookup scope**. It does not automatically:

- Instantiate all public classes.
- Execute every static initializer of classes in the module.
- Put all classes onto the heap as live objects.
- Automatically invoke static methods, enable reflection, or open internal packages.
- Replace dependency declarations in the build system/JPMS.

Therefore, “module import is slower because it loads all classes” is **not a valid conclusion from import syntax alone**. However, a wider set of names can increase the chance of **simple-name collisions** and reduce dependency explicitness per source file.

### 4.2. `import module` is not only for named modules

`BaseImports.java` has no `module-info.java` and still uses `import module java.base;`. This feature serves both classpath/unnamed-module programs and JPMS programs, provided the imported module **is readable (readable)** by the module containing the compilation unit.

## 5. Combining Module Import with Single-Type Import

Single-type import lets you pin a specific name while most remaining APIs are looked up through module import.

```java
// File: SingleTypeAndModule.java
import module java.base;
import java.time.LocalDate;
import java.util.List;

public class SingleTypeAndModule {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2026, 11, 27);
        List<String> labels = List.of("A", "B");

        Map<String, Integer> lengths = Map.of(
                labels.get(0), 1,
                labels.get(1), 2);

        System.out.println(date);
        System.out.println(lengths);
    }
}
```

Here:

- `LocalDate` is imported **specifically** via `import java.time.LocalDate;`.
- `List` is imported **specifically** via `import java.util.List;`.
- `Map` has no single-type import yet is still recognized via `import module java.base;`.
- Imports that overlap in meaning with a module import remain valid; the compiler does not error merely because you explicitly import a type that the module could also bring into scope.

**A more valuable scenario:** when multiple modules bring in types sharing the same simple name, a single-type import states the author's **specific intent**. This is the conflict-resolution approach recommended in the Java 25 documentation.

## 6. Classic Error Case: `java.util.List` and `java.awt.List`

`java.base` exports `java.util.List` (the Collections API interface), while `java.desktop` exports `java.awt.List` (an AWT UI component). When importing both modules, the compiler may not know which `List` is meant.

**Intentional compile-error example:**

```java
// File: AmbiguousList.java — expected to FAIL on javac.
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List<String> names = List.of("Lan", "Minh");
}
```

`List` in the field declaration could refer to interface `java.util.List` or class `java.awt.List`. The Java compiler does not infer from the generic type argument or initializer to decide it “must” be the collection. Name resolution must happen **before** type-checking expressions under language rules.

### 6.1. First fix — single-type import

```java
// File: ResolveListSingle.java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolveListSingle {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        System.out.println(names.size());
    }
}
```

`import java.util.List;` is a single-type import, so when using the simple name `List`, the type is clearly specified. This approach is especially suitable when **only one name collides** and you want to keep using module imports for the rest.

### 6.2. Second fix — write the fully qualified name

```java
// File: ResolveListQualified.java
import module java.base;
import module java.desktop;

public class ResolveListQualified {
    public static void main(String[] args) {
        java.util.List<String> names =
                java.util.List.of("Lan", "Minh");
        System.out.println(names.size());
    }
}
```

A fully qualified name does not depend on which import wins when a simple name collides. Use this when **both** types named `List` are needed in the same file, or when one spot requires absolute clarity. However, repeating full names too often can hurt readability.

### 6.3. Rule that does not work

Do not try to fix this by importing **two single-type imports** with the same simple name:

```java
// INVALID — two different single-type imports with the same name List.
import java.util.List;
import java.awt.List;
```

This fails immediately at the declarations: Java does not allow two single-type imports with the same simple name pointing to two different types. Having `import module java.base;` in the file as well does not make this error go away.

## 7. Combining Module Import with `import package.*;`

The syntax `import java.util.*;` is **type-import-on-demand**: it brings accessible types of one package into scope when needed. It differs from module import in coverage:

| Import | Type Lookup Region |
|---|---|
| `import java.util.*;` | Only package `java.util`; does not automatically include `java.util.stream` |
| `import java.util.stream.*;` | Accessible types in package `java.util.stream` |
| `import module java.base;` | Exported packages of `java.base` (spanning many different packages) |
| `import module java.desktop;` | Exported packages of `java.desktop` and transitive export scope permitted by the JLS |

An important Java 25 point: **a package's type-import-on-demand can shadow a name brought in by a module import**. This lets you select one package when multiple modules contain colliding class names.

### 7.1. Selecting `java.util.List` via package import

```java
// File: ResolveListPackage.java
import module java.base;
import module java.desktop;
import java.util.*;

public class ResolveListPackage {
    public static void main(String[] args) {
        List<String> names = List.of("Java", "25");

        System.out.println(names);
    }
}
```

Although two module imports bring in two `List` types, `import java.util.*;` gives `java.util.List` precedence over `List` imported solely via a module. This is a **shadowing** rule, not the Java compiler guessing a type because it sees `List<String>`.

### 7.2. Selecting `java.awt.List` via package import

You can do the reverse:

```java
// File: ResolveAwtList.java
import module java.base;
import module java.desktop;
import java.awt.*;

public class ResolveAwtList {
    List uiList; // java.awt.List

    java.util.List<String> model =
            java.util.List.of("Java", "25");
}
```

The example only declares a `java.awt.List` field to illustrate name resolution; **do not instantiate an AWT UI** in a headless environment. If collections and AWT are both needed in the same file, the clearest practice is usually specifying `java.util.List` with a single-type import or a fully qualified name as appropriate.

### 7.3. Do not mechanically import two packages with colliding names

If you write:

```java
import module java.base;
import module java.desktop;
import java.util.*;
import java.awt.*;

// Using List becomes ambiguous again because of the two package imports.
```

Two type-import-on-demand declarations both introduce `List` at an equal level; they cannot decide a unique type on their own. In this case, use a valid single-type import or a fully qualified name.

**Takeaway:** a package wildcard resolves conflicts between **a package import** and **a module import**, yet it does not resolve conflicts between **two package wildcard imports** that also contain that name.

## 8. Shadowing and Name-Lookup Precedence: Practical Rules

When multiple declarations can bring a simple name into a file, you can start with the table below. This summarizes typical cases in this lesson and does not replace the full scope and shadowing rules of the Java Language Specification.

| Situation | Outcome |
|---|---|
| `import module java.base;` and using only `java.util.List` | Simple name `List` works |
| Two module imports with colliding `List` | `List` is ambiguous unless disambiguated |
| Two module imports + `import java.util.List;` | `List` resolves to `java.util.List` |
| Two module imports + `import java.util.*;` | `List` from `java.util` shadows module-import candidates |
| Two module imports + `import java.util.*;` and `import java.awt.*;` | `List` may be ambiguous |
| Two different single-type imports with the same simple name | Compile error right at the imports |
| Type in the same package/scope or nested type with matching name | Specific declaration shadowing rules apply |
| Writing full `java.util.List` | Does not resolve `List` as a simple name via imports |

**Do not reason by import line order.** Placing `import module java.desktop;` before or after `import module java.base;` **is not a precedence mechanism**. Correctness depends on **import kind, scope, shadowing, and accessibility** per the JLS.

### 8.1. When the same file declares a type of its own

A top-level or nested type declared by the program can shadow types brought in through on-demand imports under Java rules. Example:

```java
// File: LocalReport.java
import module java.base;

class Report {
    String title;
}

public class LocalReport {
    public static void main(String[] args) {
        Report report = new Report();
        report.title = "Quarterly";
        System.out.println(report.title);
    }
}
```

Even though module import brings in many names, the `Report` type defined in the file remains the local `Report`. On-demand imports do not prohibit writing your own classes. However, if a single-type import has the same simple name as another top-level type in the compilation unit, a duplicate-name error can occur at compile time.

## 9. Combining Module Import with Single-Static Import

**Module import only brings in public top-level classes/interfaces**; it does not automatically bring static methods or constants into scope as unqualified names.

For example, `Math.max(…)`: `import module java.base;` makes the simple name `Math` available (in fact `java.lang.Math` is also in the implicit `java.lang.*` import), yet it does not let you call bare `max(1, 2)`. To do that, you need a single-static import:

```java
// File: ModulePlusStatic.java
import module java.base;

import static java.lang.Math.max;
import static java.util.Map.entry;

public class ModulePlusStatic {
    public static void main(String[] args) {
        int larger = max(19, 25);

        Map<String, Integer> scores = Map.ofEntries(
                entry("Lan", 19),
                entry("Minh", 25));

        System.out.println("Max=" + larger);
        System.out.println(scores);
    }
}
```

Explanation:

- `Map` can be written by simple name because `java.util.Map` belongs to module `java.base`.
- `Map.ofEntries(…)` is a static method **invoked through the type name**, needing no static import.
- `entry(…)` is a static method of `Map`, called **without a prefix** thanks to `import static java.util.Map.entry;`.
- `max(…)` is a static method of `Math`, explicitly imported via `import static java.lang.Math.max;`.
- Module import and static import **complement** each other; they do not conflict simply because both use `java.base`.

The program prints a max value of `25` and a map with two entries. Map iteration order should not be asserted unless ordering is designed.

### 9.1. Variant without static import

This code is also completely valid and often clearer when method names are short/generic:

```java
// File: QualifiedCalls.java
import module java.base;

public class QualifiedCalls {
    public static void main(String[] args) {
        int larger = Math.max(19, 25);
        Map<String, Integer> scores = Map.ofEntries(
                Map.entry("Lan", 19),
                Map.entry("Minh", 25));

        System.out.println(larger);
        System.out.println(scores);
    }
}
```

With large APIs, calling `Math.max(…)` or `Map.entry(…)` can be more readable than bare `max(…)` or `entry(…)`. Therefore, **static import is a readability choice**, not something you must add after every module import.

## 10. Combining Module Import with Static-Import-on-Demand

The syntax `import static java.lang.Math.*;` imports **accessible static members** of `Math` on demand.

```java
// File: StaticWildcardDemo.java
import module java.base;
import static java.lang.Math.*;

public class StaticWildcardDemo {
    public static void main(String[] args) {
        double radius = 2.0;

        double area = PI * pow(radius, 2);
        double rounded = round(area * 100.0) / 100.0;

        List<String> labels = List.of("Circle", "Area");

        System.out.println(labels);
        System.out.println(rounded);
    }
}
```

In the example:

- `PI`, `pow(…)`, and `round(…)` come from **static wildcard import**, not module import.
- `List` comes from module import of `java.base`.
- Using both import lines together does not cause the JVM to run static initializers of every class.
- `Math.*` imports only static members of `Math`; it does **not** import all classes in `java.lang`.

### 10.1. Comparing static wildcard with specific static imports

| Choice | Advantage | Risk |
|---|---|---|
| `import static Math.PI;` | Makes used constant clear | Must add imports when using new constants |
| `import static Math.pow;` | Makes used method clear | Can obscure call origin if method name is overly generic |
| `import static Math.*;` | Concise for formulas using many functions | Can increase method/field name collisions |
| Using `Math.PI`, `Math.pow(…)` | No static import needed, easy to trace origin | Slightly longer code |
| `import module java.base;` | Helps look up many types | **Does not replace** any static import choice above |

For most long-lived codebases, static-import only constants/methods that genuinely clarify expressions; avoid pulling too many colliding static member names into the same file.

### 10.2. Static imports can also involve nested types

Under the Java Language Specification, static imports can import **accessible static member types**, not only constants and methods. For example, `Map.Entry` is a static member interface of `Map`.

```java
// File: StaticNestedType.java
import module java.base;
import static java.util.Map.Entry;

public class StaticNestedType {
    public static void main(String[] args) {
        Entry<String, Integer> value = Map.entry("a", 1);
        System.out.println(value.getKey());
    }
}
```

Distinction: `import module java.base;` brings in top-level type `Map`; `import static java.util.Map.Entry;` makes member type name `Entry` directly usable. Do not mistake `Entry` for a top-level type brought in by module import.

## 11. Combining All Four Import Kinds in One File

One file can combine **module**, **single-type**, **package wildcard**, and **static imports**. The following example builds a small numeric summary:

```java
// File: CombinedImports.java
import module java.base;             // Many public types from java.base
import java.time.LocalDate;          // One explicitly specified type
import java.util.concurrent.*;       // Types in one package
import static java.lang.Math.max;    // One static method
import static java.util.Comparator.reverseOrder; // One static method

public class CombinedImports {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(4, 9, 2, 7);

        List<Integer> descending = numbers.stream()
                .sorted(reverseOrder())
                .toList();

        CompletableFuture<Integer> answer =
                CompletableFuture.completedFuture(
                        max(numbers.get(0), numbers.get(1)));

        System.out.println("Date: " + LocalDate.of(2026, 11, 27));
        System.out.println("Sorted: " + descending);
        System.out.println("Max of first pair: " + answer.join());
    }
}
```

**Origin of each simple name:**

| Name in Code | Origin |
|---|---|
| `List` | `import module java.base;`, from `java.util` |
| `LocalDate` | Single-type import `java.time.LocalDate` |
| `CompletableFuture` | Type-import-on-demand `java.util.concurrent.*` |
| `reverseOrder(…)` | Single-static import `Comparator.reverseOrder` |
| `max(…)` | Single-static import `Math.max` |
| `String`, `System` | Implicit `java.lang.*` import in ordinary Java; `java.base` also exports `java.lang` |

Run:

```bash
javac --release 25 CombinedImports.java
java CombinedImports
```

Illustrative output:

```text
Date: 2026-11-27
Sorted: [9, 7, 4, 2]
Max of first pair: 9
```

If you want to focus strictly on the four concepts without relying on `CompletableFuture`, you can replace it with a synchronous computation. Using `CompletableFuture.completedFuture(…)` here **does not create real asynchronous work**; it only demonstrates package-level type import.

## 12. Difference Between Module Import and JPMS `requires`

This is one of the most critical misconceptions. There are two independent questions:

1. **Which modules can the source's module read?** That is a JPMS **readability/dependency** relation, determined by module resolution and `requires` declarations (for named modules).
2. **In the source file, which simple names should be used instead of fully qualified names?** That is the job of `import ...;`.

`import module M;` **creates no new readability relationship**. Under JLS 25, if module `M` is not read by the current module, importing `M` is a compile error. In a named module, `requires M;` or an appropriate readability path is typically required.

### 12.1. Named module example with `java.sql`

Structure:

```text
src/
└── com.example.reports/
    ├── module-info.java
    └── com/example/reports/ReportApp.java
```

File `module-info.java`:

```java
module com.example.reports {
    requires java.sql;
}
```

Source file:

```java
// File: src/com.example.reports/com/example/reports/ReportApp.java
package com.example.reports;

import module java.sql;
import module java.base;
import java.util.List;

public class ReportApp {
    public static void main(String[] args) {
        Connection connection = null; // Type from java.sql
        List<String> columns = List.of("id", "name");

        System.out.println(columns);
        System.out.println(connection == null);
    }
}
```

With `requires java.sql;`, module `com.example.reports` reads `java.sql`. Meanwhile, `import module java.sql;` allows `Connection` to be written by simple name instead of `java.sql.Connection`. `java.base` is always the base module read by named modules under Java SE rules.

If you delete `requires java.sql;` while keeping `import module java.sql;` in a named module, a readability error occurs: the compiler cannot permit importing an unread module. Adding more import declarations **does not fix** a missing JPMS dependency.

### 12.2. Exports and `requires transitive`

A module import grants access to public top-level types in:

- Packages that the imported module **exports to the module being compiled**.
- Packages exported by other modules that the current module reads **by virtue of reading the imported module**, such as `requires transitive` relationships.

That does **not** mean module import sees every `internal` package, every `opens`, or every module present on the module path.

Example:

```text
module inventory.api {
    exports com.acme.inventory.api;
    requires transitive java.logging;
}

module inventory.client {
    requires inventory.api;
}
```

In `inventory.client`'s source, `import module inventory.api;` can bring public types from `com.acme.inventory.api` and exported packages of `java.logging` into scope along the transitive read path. If `inventory.api` only had `requires java.logging;` without `transitive`, `inventory.client` would not automatically read `java.logging` through `inventory.api` this way.

**API documentation:** merely being a `public` class is insufficient for import from outside a named module. Its containing package must be appropriately exported, and the reading module must have access permission.

## 13. Module Import Does Not Replace Wildcard Imports for Static Members

A comparison table useful during code review:

| Code | Outcome |
|---|---|
| `import module java.base;` then `List.of("a")` | Valid: `List` is an imported type; `of` is called via the type |
| `import module java.base;` then `of("a")` | Invalid without a static import or same-named method |
| `import static java.util.List.of;` then `of("a")` | Valid: static method `of` is imported |
| `import java.util.*;` then `Collections.emptyList()` | Valid: `Collections` is a type from the package |
| `import java.util.*;` then `emptyList()` | Invalid without a static import or same-named method |
| `import static java.util.Collections.emptyList;` then `emptyList()` | Valid: static member is imported |
| `import module java.base;` then `Math.max(1,2)` | Valid: static call via class name |
| `import module java.base;` then `max(1,2)` | Invalid without a static import or same-named method |

Example illustrating both call styles side by side:

```java
// File: StaticCalls.java
import module java.base;
import static java.util.List.of;

public class StaticCalls {
    public static void main(String[] args) {
        List<String> left = List.of("A", "B");
        List<String> right = of("C", "D");

        System.out.println(left);
        System.out.println(right);
    }
}
```

Output:

```text
[A, B]
[C, D]
```

**Do not confuse:** `import static java.util.List.of;` does not import all types from `java.util`. If you remove the module import and have no `import java.util.List;`, the name `List` will not be recognized merely because you static-imported its `of` method. Static imports and type imports have different scopes.

## 14. Compact Source Files in Java 25 Automatically Import `java.base`

Besides JEP 511, Java 25 finalized **JEP 512 — Compact Source Files and Instance Main Methods**. A compact source file behaves as if the top of the file already had:

```java
import module java.base;
```

Hence the short file below needs no explicit module import declaration:

```java
// File: QuickReport.java
void main() {
    List<String> users = List.of("An", "Binh", "Chi");

    Map<String, Integer> lengths = users.stream()
            .collect(Collectors.toMap(
                    Function.identity(), String::length));

    IO.println(lengths);
}
```

Run:

```bash
java QuickReport.java
```

**Distinguishing from an ordinary compilation unit:**

- A compact source file has an implicitly declared class and automatically gets import-on-demand for exported packages from `java.base`.
- An ordinary named class, even with an instance `main()`, does **not** automatically import all of `java.base`. It retains the traditional implicit `java.lang.*` import; for `List` or `Collectors` you need a specific import, package wildcard, or module import.
- `IO.println(…)` uses the `java.lang.IO` class in Java 25. Methods `println`/`readln` are not automatically static-imported in Java 25 final; calling bare `println("...")` requires a static import or a method you declare.

Example compact source combined with a static import:

```java
// File: CompactAndStatic.java
import static java.lang.Math.max;

void main() {
    List<Integer> numbers = List.of(7, 25, 11);
    int largest = numbers.stream()
            .reduce(Integer.MIN_VALUE, (a, b) -> max(a, b));

    IO.println(largest);
}
```

It uses `List` from compact source's implicit `java.base` import and `max(…)` from an explicit static import. No `--enable-preview` is needed in JDK 25.

## 15. Collisions with `java.lang` and Modern Types

Java always imports `java.lang.*` implicitly for ordinary compilation units. In Java 25, `java.base` has many other exported packages, including `java.lang.classfile`, which contains `Label`. If `java.desktop` is also imported, package `java.awt` has a type with the same name `Label`.

```java
// File: AmbiguousLabel.java — intentionally errors on javac.
import module java.base;
import module java.desktop;

class AmbiguousLabel {
    Label label;
}
```

When the compiler sees `Label`, it can find two types:

- `java.lang.classfile.Label`.
- `java.awt.Label`.

This is a valid **simple-name collision** requiring resolution, not a compiler bug. You can choose:

```java
// File: ResolveLabel.java
import module java.base;
import module java.desktop;
import java.awt.Label;

class ResolveLabel {
    Label label; // Explicitly specifies java.awt.Label
}
```

Or use the fully qualified name `java.lang.classfile.Label` if that is the type actually needed in class-file analysis code.

**Do not equate the two `Label` types**: one belongs to the Class-File API, and the other belongs to AWT. When using module imports in large sources, apply single-type imports for important names and run compilation checks to avoid ambiguities when new APIs are added in future JDK releases.

## 16. Imports and Readability When Using the Java SE Aggregating Module

Java 25 also includes module `java.se`, which aggregates the modules of the Java SE platform via transitive dependencies. You can write:

```java
import module java.se;
```

However, for an application that does not declare a JPMS module and runs on the classpath, **`java.se` is not necessarily in the default root modules set**, so the example must be configured so the module is resolved. With JDK 25, Oracle instructs adding the option:

```bash
javac --release 25 --add-modules java.se SeAggregateDemo.java
java --add-modules java.se SeAggregateDemo
```

Example:

```java
// File: SeAggregateDemo.java
import module java.se;

public class SeAggregateDemo {
    public static void main(String[] args) {
        List<String> data = List.of("a", "b");
        System.out.println(data);
    }
}
```

For a program needing only collections or streams, there is **no need** to widen to the entire Java SE platform; `import module java.base;` usually scopes better. For named modules, readability of `java.se` must be established via `requires java.se;` or a matching relationship.

### 16.1. Why not use `--add-exports` to fix import errors?

If a type sits in a package **not exported by the module**, module import does not make it public API. `--add-exports` is an access-override mechanism for limited compatibility/diagnostic cases, not a new module-import design strategy. Prefer supported public APIs rather than turning internal JDK packages into production dependencies.

## 17. Maintainable Import Strategies in Real Projects

When designing coding conventions for a Java 25 codebase, these principles apply:

1. **Prioritize readability.** If a file only needs 2–3 types, single-type imports clearly express dependencies. If a file mainly uses APIs from multiple exported packages of one module, consider module import.
2. **Use package wildcards intentionally.** When conflicts arise between module imports, a package import can resolve them via shadowing, though it opens potential conflicts with other wildcards.
3. **Make colliding type names explicit.** For example, `java.util.List` and `java.awt.List`: single-type import or fully qualified name where suitable; do not guess by import order.
4. **Use static imports when they benefit expressions.** `Math.max(…)` is easy to trace; `max(…)` may be cleaner in numeric algorithms. Do not static-import everything.
5. **Keep JPMS explicit.** In named modules, `requires` still belongs in `module-info.java`. Do not confuse `import module` with dependency declarations.
6. **Respect source compatibility.** If a library must compile targeting 17/21, do not introduce `import module` into that source set. A newer runtime does not make an older compiler target accept new syntax.
7. **Verify with `javac` and CI.** IDEs may collapse imports or configure auto-import differently; the final source of truth is a build on the designated toolchain.
8. **Evaluate changes when upgrading JDKs.** A module newly exporting a class with the same simple name can create ambiguity with an existing module import; compile against the target JDK.

### 17.1. When not to choose module import

- Source uses only a few clear types while the module exports very many packages.
- Multiple modules contain colliding type names and source frequently needs both.
- A source-published library must compile with an older `--release`.
- Project conventions require listing explicit imports for static analysis or API review.
- Code depends on internal JDK packages; module import does not make those packages valid.

This is a **code maintainability** decision, not classifying module import as legacy. JEP 511 is final in Java 25 and ready for production code when compatibility targets permit.

## 18. Troubleshooting: Common Errors When Combining Imports

| Symptom | Cause | Fix |
|---|---|---|
| `javac` reports `module` invalid in import | Older compiler or source level | Use JDK 25, `--release 25` |
| `List` ambiguous with `java.desktop` | `java.awt.List` and `java.util.List` | `import java.util.List;` or fully qualified |
| `Label` ambiguous | `java.awt.Label` and `java.lang.classfile.Label` | Appropriate single-type import |
| After adding `java.util.*`, `List` points to unintended type | Package wildcard shadows module import | Use single-type import or full name |
| Two single-type imports with same name error immediately | Duplicate simple name pointing to two different types | Keep one import, use full name for the other |
| Calling `max(…)` fails | Module import does not static-import methods | Use `Math.max(…)` or `import static Math.max;` |
| Calling `of(…)` fails | `List` is present, but `List.of` is not static-imported | Call `List.of(…)` or add specific static import |
| `Collectors` unavailable with `java.util.*` | `java.util.stream` is a different package | Add stream import or module import |
| `module not read` in named module | Missing `requires` or readability | Fix `module-info.java` |
| `package is not visible` | Package unexported or module unread | Use supported public API, fix dependency properly |
| `java.se` import not found on classpath | Module not resolved in roots | Use `--add-modules java.se` when appropriate |
| Compact source runs, converting to named class fails on `List` | Named classes lack auto module import | Add explicit imports |
| Passing `--enable-preview` pointlessly for JEP 511 | Confused with JDK 23/24 preview docs | Use Java 25 final, remove preview flag |

### 18.1. Investigation workflow when the compiler reports `ambiguous`

Instead of randomly trying import lines, follow this workflow:

```mermaid
flowchart TD
    A["Compiler: type name is ambiguous"] --> B["Record the fully qualified names javac lists"]
    B --> C["Identify sources: module, package.*, or single-type"]
    C --> D{"Need only one type?"}
    D -- "Yes" --> E["Right single-type import or fully qualified"]
    D -- "No" --> F["Pick one type as simple name;<br/>use fully qualified for the other"]
    E --> G["javac --release 25"]
    F --> G
    G --> H{"Build passes?"}
    H -- "No" --> I["Also check readability / exports and other names"]
    H -- "Yes" --> J["Add test / convention note if needed"]
```

Always read **all compiler errors**: a single file may contain two conflicts (such as `List` and `Label`). Fixing one name may not make compilation succeed yet.

## 19. Scenario-Based Practice Exercises

### Exercise 1 — Shorten four single-type imports

Given:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Stream;
import java.util.stream.Collectors;
```

Replace them with exactly one Java 25 module import, then use `Stream.of("aa","bbb")` with `Collectors.toMap(…)` to create `Map<String,Integer>`. Explain why `import java.util.*;` alone is insufficient for `Collectors`.

### Exercise 2 — Resolve the `List` collision

Create `AmbiguousList.java` from Section 6. Predict the error, run the compiler, then fix it with:

- A **single-type import** for `java.util.List`.
- A **package-on-demand import** for `java.util.*`.

Explain why the second fix works even while both module imports remain in the file.

### Exercise 3 — When two package wildcards both contain `List`

Add `import java.awt.*;` to the example already using `import java.util.*;`. Can the compiler still select `List`? Keep one type via single-type import and reference the other type by its full name.

### Exercise 4 — Distinguish type imports and static members

Create a program with only `import module java.base;` and try calling bare `max(1, 2)`. Then fix it successively with `Math.max(1, 2)` and `import static java.lang.Math.max;`. Point out what changed in **scope**.

### Exercise 5 — Write a fully combined program

Use simultaneously:

```java
import module java.base;
import java.time.LocalDate;
import java.util.concurrent.*;
import static java.lang.Math.max;
```

Write `main` to create a completed `CompletableFuture<Integer>`, print the current date, and compare two numbers. Note that using `LocalDate.now()` produces different output depending on the clock, so assertions should not hardcode a fixed date.

### Exercise 6 — Using `import static java.util.Map.Entry;`

Write a program using `Entry<String,Integer>` as a variable, assigned via `Map.entry("a", 1)`. Then remove the static import and change the type to `Map.Entry<String,Integer>`. Compare readability.

### Exercise 7 — Named module and missing `requires` error

Create a named module with source containing `import module java.sql;`. Before declaring `requires java.sql;`, read the compiler error. Add the dependency in `module-info.java` and re-test. Answer why `import module java.sql;` is insufficient to establish readability.

### Exercise 8 — Compact source and static import

Write a compact source file `void main()` using `List.of(…)` without importing `java.base`. Then call `max(…)` and add `import static java.lang.Math.max;`. Explain why only one of those two operations required an explicit import declaration.

### Exercise 9 — Code review

A teammate proposes replacing **all imports** in a library that must support Java 21 with `import module java.base;`. Write a brief review covering source compatibility, CI, name resolution, and when such simplification is actually appropriate.

## 20. Completion Checklist

- [ ] Identify all five import kinds in Java 25 accurately.
- [ ] Write `import module java.base;` without using a preview flag.
- [ ] Understand module import provides public top-level types in exported packages and does not automatically static-import methods/fields.
- [ ] Know how `import java.util.*;` differs from `import module java.base;` in coverage scope.
- [ ] Resolve `java.util.List`/`java.awt.List` collisions using single-type, package wildcard, or fully qualified name.
- [ ] Avoid two different single-type imports with the same simple name.
- [ ] Know `import static Math.max;` and `import static Math.*;` have different scopes from module import.
- [ ] Know static import also applies to static nested types when valid.
- [ ] Do not assume import line order decides which name is chosen.
- [ ] Know compact source files automatically have the `java.base` import effect in Java 25.
- [ ] Do not confuse `import module M;` with `requires M;` in JPMS.
- [ ] Do not attempt to import internal/non-exported packages via module import.
- [ ] Verify compiler JDK/source target and dependency readability.
- [ ] Run passing examples and verify expected errors on intentional-error examples.
- [ ] Have import conventions clear enough for code review and JDK-upgrade maintenance.

## Official References

This lesson prioritizes the **official Java 25 specification** and finalized JEP 511 content, without using earlier previews as normative sources:

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): purpose and scope of the official feature in Java 25.
- [Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): examples combining module/package/single-type imports and handling ambiguous names.
- [Java SE 25 — Java Language Specification §7.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5): five import kinds, validity, and scope.
- [Java SE 25 — JLS §6.4.1 (Shadowing)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1): shadowing rules among declarations.
- [Java SE 25 — Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): final status of module imports in Java 25.
- [Java SE 25 — Modules and readability](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): how JPMS computes readability and exports.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): connection with compact source's implicit `java.base` import.

## Conclusion

**Module import is an official Java 25 syntax for importing multiple types from a module's exported packages.** It composes cleanly with single-type, package-on-demand, and static imports, yet **does not replace any of them unconditionally**. When modules introduce colliding simple names, select the type via a single-type import, an intentional package wildcard, or a fully qualified name. When calling unqualified static methods or constants, use the appropriate `import static`; module import only grants access to types and does not pull in static members.

In modern code, the best import choice is one that is **readable, properly scoped, conflict-controlled, and aligned with the compiler target**. Use `javac --release 25` to verify examples, keep `module-info.java` consistent with JPMS readability, and avoid misusing import declarations as a workaround for missing dependencies. That is the foundation for adopting JEP 511 sustainably without sacrificing codebase clarity.
