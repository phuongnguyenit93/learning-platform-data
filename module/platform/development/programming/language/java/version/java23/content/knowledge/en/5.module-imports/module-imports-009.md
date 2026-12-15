# Type Name Collisions and Choosing Explicit Imports

## 1. Problem: Shorter Imports Do Not Always Mean Unambiguous Type Names

Starting in **JDK 25**, Java provides official syntax:

```java
import module java.base;
import module java.desktop;
```

An `import module M;` statement brings into the source file's scope all **public top-level types** exported by module `M` and modules with eligible indirect read relationships per the specification. This allows an application to use types like `List`, `Path`, and `LocalDate` without importing each package separately.

In return, a single module often exports **multiple packages**, and multiple modules can export types **sharing the same simple name**:

- `java.util.List` and `java.awt.List` share the simple name **`List`**.
- `java.lang.classfile.Label` and `java.awt.Label` share the simple name **`Label`**.
- **Even a single** `import module java.desktop;` can cause an **`Element`** collision because both `javax.swing.text.Element` and `javax.swing.text.html.parser.Element` reside in packages exported by that module.

This is a **compile-time name ambiguity**, not a class-loading failure, dependency-injection bug, or change to JVM type safety.

This lesson belongs to the **Import module** chapter in the `JAVA_VERSION_JAVA23` module and dives into **"Type name collisions and choosing explicit imports"**. The goal is to **detect collisions, understand exact name-resolution rules, and apply low-risk fixes**, rather than forcing `import module` into every Java file.

### Version Context to Distinguish

- **Java 23 — JEP 476:** module imports introduced as **first preview**.
- **Java 24 — JEP 494:** **second preview**, adding the rule that **type-import-on-demand takes precedence over module import** when both introduce the same simple name.
- **Java 25 — JEP 511:** the syntax and rules were **standardized (final)**.
- **Java 26–27:** the mechanism continues as standard syntax, **without needing `--enable-preview`**.

As of the reference date **November 29, 2026**, **Java 25 is LTS** and **Java 27 has been released**. This lesson uses the **final semantics of JLS Java 25+**, mentioning Java 23/24 only to explain origins.

> **Priority rule when fixing errors:** if a file has multiple candidates with the same name, the clearest fix is usually **`import package.Type;`** for your intended type, or writing **`package.Type`** at the use site. Do not expect the compiler to infer your intent from constructors, generic arguments, or assigned variables.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize **`reference to List/Label/Element is ambiguous`** errors and distinguish them from `cannot find symbol` or `module not found`.
2. Explain why **module import imports multiple exported packages on demand**, increasing the number of candidates per simple name.
3. Distinguish **single-type imports**, **type-import-on-demand**, **single-module-import**, and **static imports**.
4. Correctly apply **shadowing** rules from JLS `6.4.1` and `7.5`.
5. Resolve `List`/`Label` collisions using **single-type imports**, **package wildcards**, or **fully qualified names**.
6. Understand how a **single module** can export two distinct `Element` types.
7. Spot that **two single-type imports with the same simple name** fail immediately at the imports, never solvable by reordering lines.
8. Know the difference between **module readability/exports** and **name collisions**.
9. Write **positive/negative compilation tests** on JDK 25+ and integrate them into CI.
10. Choose import conventions suited to large codebases, multi-JDK libraries, and beginner source files.

## 2. Foundation: Which Types Does `import module M;` Bring into Scope?

According to [JLS Java SE 25 `7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5), the statement:

```java
import module java.base;
```

imports **on demand** the **public top-level classes/interfaces** in packages exported by the module to the current module, plus exports from modules read indirectly via eligible `requires transitive` edges.

Three conditions are essential:

| Condition | Example | Consequence |
| --- | --- | --- |
| **Type is public top-level** | `java.util.List` is a public top-level interface. | Eligible candidate for simple name `List`. |
| **Package is exported and accessible** | `java.base` exports `java.util`. | Public types in `java.util` are usable when module access holds. |
| **Module is read/resolved** | A named module must declare `requires java.desktop;` to read it. | `import module` **grants no additional module readability**. |

**Importing does not download libraries from a repository** or run code when the compiler sees the statement. It is strictly a **compile-time name-resolution** mechanism.

### 2.1. Import Scope Belongs to One Source File

JLS `7.5` specifies that import scope covers only the **compilation unit** containing the import line. For example:

```text
src/
├── Employee.java       // import module java.base;
└── Payroll.java        // Does NOT automatically inherit Employee.java's import
```

If `Payroll.java` needs `List`, it must declare its own import (or use a fully qualified name), even though it sits in the same package as `Employee.java`.

**There is no "project-wide" import simply because one file used `import module`**. Every import creates local scope; it never modifies `module-info.java` or other files.

### 2.2. Importing Colliding Types Does Not Immediately Cause an Error

Declaring:

```java
import module java.base;
import module java.desktop;
```

**is not an error by itself**, despite containing several colliding name pairs. An error occurs only when the source file **references a simple name** for which name-resolution rules cannot pick a unique type.

Example printing only a static string:

```java
import module java.base;
import module java.desktop;

public class BothImportsButNoConflict25 {
    public static void main(String[] args) {
        System.out.println("Imports alone are valid");
    }
}
```

Multiple `List` candidates exist, yet the code never references `List` by simple name, so no ambiguity arises here.

### 2.3. Name-Resolution Model

```mermaid
flowchart TD
    A["Source uses simple type name T"] --> B["Visible type declarations"]
    B --> C{"Does T have an explicit declaration in scope?"}
    C -->|"Yes and valid"| D["Apply shadowing / lookup rules"]
    C -->|"No"| E["Check on-demand imports"]
    E --> F{"Only one candidate left?"}
    F -->|"Yes"| G["Resolve T"]
    F -->|"Multiple"| H["Compile error: ambiguous"]
    F -->|"None"| I["Cannot find symbol / inaccessible"]
    D --> G
```

This diagram is a **conceptual model** and does not replace every rule for **shadowing, lexical scope, current package, and the Java Language Specification**. Consult the JLS for special cases involving nested classes, top-level declarations, or static imports.

## 3. Starting with a Real Error: `List` from `java.base` and `java.desktop`

In modern Java:

- `java.util.List` is a **generic interface** representing a sequence of elements.
- `java.awt.List` is an **AWT component class** for GUIs, not the generic `List<E>` collection type.

Both are **public top-level types** sharing the simple name **`List`**.

### 3.1. Intentionally Invalid File `AmbiguousList25.java`

```java
import module java.base;
import module java.desktop;

public final class AmbiguousList25 {
    List<String> items = List.of("a", "b");
}
```

On JDK 25+:

```bash
javac --release 25 AmbiguousList25.java
```

**Expected:** the compiler exits with a **non-zero exit code** and reports `List` as ambiguous, citing candidates from `java.util` and `java.awt`.

**Do not assume that because `List<String>` is parameterized, the compiler will pick `java.util.List`.** Java resolves **the type name** before inspecting type arguments; the ambiguity remains an error.

### 3.2. Why Doesn't Java Guess from `List.of`?

Some IDEs suggest fixing it to `java.util.List`, yet the compiler **does not infer programmer intent** like "`List.of` belongs to Collections, so pick that one". Simple-name resolution must be determined explicitly in Java source code.

This protects **language stability**: adding a new overload, method, or module must never cause the compiler to silently switch types based on a detail inside a usage expression.

### 3.3. Simplest Fix: Import the One Type You Want

```java
import module java.base;
import module java.desktop;

import java.util.List;

public final class ClearList25 {
    public static void main(String[] args) {
        List<String> items = List.of("a", "b");
        System.out.println(items);
    }
}
```

Run:

```bash
javac --release 25 ClearList25.java
java ClearList25
```

Output:

```text
[a, b]
```

`import java.util.List;` is a **single-type-import declaration**. It brings one **specific** type into scope and **shadows** on-demand candidates with the same simple name from module imports.

**This is usually the best choice** when a class uses `List` repeatedly. One explicit import line tells reviewers immediately which type is meant.

## 4. `Label` Collision: Class-File API and AWT Coexist

Another surprising collision because both types live in the JDK:

| Simple Name | Fully Qualified Type | Module | Role |
| --- | --- | --- | --- |
| `Label` | `java.lang.classfile.Label` | `java.base` | Interface of the **Class-File API** (finalized in JDK 24). |
| `Label` | `java.awt.Label` | `java.desktop` | AWT GUI component. |

**The Class-File API became final in JDK 24 via JEP 484**, making this a real collision in JDK 25–27 rather than an artifact of an old preview.

### 4.1. Negative Case `AmbiguousLabel25.java`

```java
import module java.base;
import module java.desktop;

public final class AmbiguousLabel25 {
    Label target;
}
```

```bash
javac --release 25 AmbiguousLabel25.java
```

**Expected:** ambiguous `Label` error. Not because `java.base` cannot read `java.desktop`, but because both are imported and **both supply the same simple name**.

### 4.2. Fix When Code Uses AWT

```java
import module java.base;
import module java.desktop;

import java.awt.Label;

public final class AwtLabel25 {
    public static void main(String[] args) {
        System.out.println(Label.class.getName());
    }
}
```

Output:

```text
java.awt.Label
```

The example uses a **class literal**, instantiating no AWT window or component. Consequently it can run in most CI/headless environments without a display.

### 4.3. Fix When Code Uses the Class-File API

```java
import module java.base;
import module java.desktop;

import java.lang.classfile.Label;

public final class ClassFileLabel25 {
    public static void main(String[] args) {
        System.out.println(Label.class.getName());
    }
}
```

Output:

```text
java.lang.classfile.Label
```

**Do not assume this turns `java.lang.classfile.Label` into an AWT GUI label.** They are two **independent types** that merely share a simple name.

### 4.4. Do Not Use a Single Import to Hide Using Both

If a file genuinely needs both `Label` types:

```java
import module java.base;
import module java.desktop;

import java.awt.Label;

public final class TwoLabels25 {
    Label uiLabel; // java.awt.Label

    java.lang.classfile.Label bytecodeLabel;
}
```

This is a **deliberate choice**: the frequently used name gets a single-type import, while the other is written **fully qualified** at its use sites. If both appear heavily, consider **splitting classes by responsibility** rather than scattering long full names throughout the file.

## 5. Even One Module Collides: `Element` in `java.desktop`

A noteworthy pitfall of module imports: **you do not need two module imports** to get a collision.

`java.desktop` exports multiple packages, including:

- `javax.swing.text.Element` — a **public interface**.
- `javax.swing.text.html.parser.Element` — a **public class**.

Both share the simple name **`Element`**.

### 5.1. Negative Case `AmbiguousElement25.java`

```java
import module java.desktop;

public final class AmbiguousElement25 {
    Element element;
}
```

```bash
javac --release 25 AmbiguousElement25.java
```

**Expected:** compile error because `Element` is ambiguous.

This is a **direct example from JLS `7.5.5**: a single module import spans multiple packages exported by the same module, so **by itself** it can introduce colliding type names into scope.

### 5.2. Fixing with an Explicit Import

```java
import module java.desktop;

import javax.swing.text.Element;

public final class SwingElement25 {
    public static void main(String[] args) {
        System.out.println(Element.class.getName());
    }
}
```

Output:

```text
javax.swing.text.Element
```

When the parser class is needed instead, pick:

```java
import javax.swing.text.html.parser.Element;
```

Or write both with fully qualified names:

```java
javax.swing.text.Element documentElement;
javax.swing.text.html.parser.Element parserElement;
```

**Lesson:** You cannot always avoid collisions merely by "cutting down from two module imports to one". You must examine **which packages a module exports**.

## 6. Collision Resolution Strategies: Ordered from Clarity to Convenience

For the second half of this lesson, this is the **most important decision table**.

| Approach | Example | Pros | Limits |
| --- | --- | --- | --- |
| **Single-type import** | `import java.util.List;` | Clearest, easy to review, stable resolution. | Adds one line per chosen type. |
| **Fully qualified type** | `java.util.List<String>` | Needs no import; explicit right at the use site. | Verbose if repeated often. |
| **Type-import-on-demand** | `import java.awt.*;` | Since JDK 24, shadows module imports for that package. | Pulls in many other package types; harder to see type choices in large files. |
| **Reduce module imports** | Drop `import module java.desktop;` when unneeded. | Shrinks candidate set and source dependencies. | A single module can still collide (`Element`). |
| **Split classes/source files** | UI class uses AWT; bytecode class uses Class-File API. | Separates responsibilities and reduces naming/dependency coupling. | Requires refactoring if a class currently mixes concerns. |
| **All explicit imports** | `import java.util.List;` + types actually used. | Easy to standardize across large libraries. | More lines than a module import. |

### 6.1. Patterns Based on Frequency of Use

- Use `List` often and want `java.util.List`: **single-type import**.
- Need both `java.util.List` and `java.awt.List`, where the second appears once: import the frequent one and **write the full name** for the other.
- Use dozens of AWT types and few `java.base` types: consider **`import java.awt.*;`** or single-type imports per style guide; do not default to wildcards.
- Only need `java.sql`/`java.time` without GUI: omit `java.desktop` import unless justified.
- Two unrelated API families inside one class: consider splitting classes rather than inventing workarounds.

**Java has no import-aliasing syntax like `import java.util.List as CollectionList`**. When two types sharing a simple name are genuinely needed, **full names** or restructuring code are the standard solutions.

## 7. Precedence Rule: Single-Type Imports Shadow Module Imports

### 7.1. Example

```java
import module java.base;
import module java.desktop;
import java.util.List;

public final class SingleTypeWins25 {
    private final List<String> values = List.of("x", "y");

    public int size() {
        return values.size();
    }
}
```

`import java.util.List;` **explicitly selects one type**. `List` candidates brought in on demand by module imports are shadowed whenever the source uses simple name `List`.

**It is not an error** to "import both a module and a class of the same name"—this is precisely Oracle's recommended resolution.

### 7.2. Does Import Line Order Matter?

Reordering to:

```java
import java.util.List;
import module java.desktop;
import module java.base;
```

**changes nothing**. This is not a **"last import wins"** rule. Java resolution relies on **declaration kind and scope/shadowing rules**, not whether an import sits above or below another.

Keeping a consistent import sort order in a style guide is still good for minimizing diffs, purely as a **formatting convention**.

### 7.3. Two Single-Type Imports with the Same Simple Name Are an Error

**Intentionally invalid** example:

```java
import java.util.List;
import java.awt.List;

public final class DuplicateSingleType25 {
    public static void main(String[] args) {
        System.out.println("Compiler rejects the import declarations");
    }
}
```

Per **JLS `7.5.1**, if two single-type imports introduce **different types sharing the same simple name**, it is a **compile-time error at the import declarations**, even if the body never references `List`.

This differs from two **module imports** providing **on-demand** candidates: module imports may coexist, and ambiguity triggers only **when the name is referenced**.

### 7.4. Do Not Declare a Top-Level Class Matching a Single-Type Import

In one compilation unit:

```java
import java.util.List;

// Intentionally invalid: top-level class with the same simple name List.
class List {
}
```

This is also a **compile-time error**, because a top-level class declaration in the same compilation unit conflicts with the single-type import under `7.5.1`.

**Distinction:** shadowing by nested or local type declarations follows separate scope rules; do not apply one flat precedence table blindly across every lexical scope.

## 8. JDK 24 Rule: Package Wildcards Can Shadow Module Imports

**JEP 494** (second preview in Java 24) introduced the rule that **type-import-on-demand declarations shadow module import declarations**. This rule remains in **JEP 511 final from Java 25**.

### 8.1. Example `PackageImportWins25.java`

```java
import module java.base;
import module java.desktop;
import java.awt.*;

public final class PackageImportWins25 {
    public static void main(String[] args) {
        System.out.println(List.class.getName());
        System.out.println(Label.class.getName());
    }
}
```

Compile and run on JDK 25+:

```bash
javac --release 25 PackageImportWins25.java
java PackageImportWins25
```

Expected output:

```text
java.awt.List
java.awt.Label
```

`import java.awt.*;` is a **type-import-on-demand** for a single package. `List` and `Label` from that package take precedence over **module-import-on-demand** candidates.

### 8.2. Yet Two Package Wildcards Still Collide

Consider:

```java
import java.awt.*;
import java.util.*;

public final class TwoPackageWildcards25 {
    List items;
}
```

This is a **negative case**. Both `java.awt.List` and `java.util.List` come from **type-import-on-demand** declarations with no single-type import to pick between them. The result is an ambiguous `List`.

**Do not assume one wildcard import beats another by line order.** The rule that a **package wildcard shadows a module import** does not mean one package wildcard shadows another package wildcard.

### 8.3. When Not to Choose a Wildcard to Fix an Error?

In large codebases, if you only need to disambiguate `List`, writing:

```java
import java.util.List;
```

is usually **safer and clearer** than writing:

```java
import java.util.*;
```

because a wildcard exposes every other simple name in that package, risking new collisions as dependencies or JDKs evolve.

**Conclusion:** Package wildcards are a **valid mechanism** to shadow module imports from JDK 24 onward, yet **not the default recommendation** when only one or two types collide.

## 9. Fully Qualified Names: Independent of Import Precedence

### 9.1. Using Both `List` Types in One File

```java
import module java.base;
import module java.desktop;

public final class FullyQualified25 {
    public static void main(String[] args) {
        java.util.List<String> data =
                java.util.List.of("alpha", "beta");

        System.out.println(data);
        System.out.println(java.awt.List.class.getName());
    }
}
```

Output:

```text
[alpha, beta]
java.awt.List
```

There is no bare simple name `List` in the body; each type carries its **full package path**, so the compiler never has to pick between two simple-name candidates.

### 9.2. Should FQNs Be Used in Public APIs?

Java **bytecode signatures** always encode full type identities; imports merely shorten source code. Writing `java.util.List` in a public API source file **does not change the binary contract**, though it can lengthen source lines.

Prefer FQNs where:

- Two different types with the same name **genuinely appear together**.
- A key method or public signature benefits from unmistakable clarity.
- The file rarely uses that type and adding an import adds clutter.
- Reviewers need immediate visual confirmation of which API is referenced.

Avoid writing every type as an FQN just to "avoid imports", as it severely harms readability.

### 9.3. Splitting Classes Is an Architectural Solution When Warranted

If a single class handles both AWT and the Class-File API, repeatedly writing `java.awt.Label` and `java.lang.classfile.Label` may signal **mixed responsibilities**. You can split into:

- `UiLabelPresenter` using AWT.
- `BytecodeLabelInspector` using the Class-File API.
- An orchestration class exchanging a clean intermediate model.

Splitting classes is a **design decision**, not a compiler mandate. Apply it when it improves cohesion and maintainability.

## 10. Scope, Same-Package Types, and Self-Declared Type Names

Collisions do not stem solely from imports. Java has distinct rules for **same-package type declarations**, **nested types**, **type parameters**, **local classes**, and obscured names.

### 10.1. Type in the Same Package

Suppose an application package contains `com.acme.model.List`. Another source file in the same package has:

```java
package com.acme.model;

import module java.base;

public final class Inventory {
    List customList; // resolves to com.acme.model.List if such a class exists.
}
```

This **snippet depends on another class not shown here** (`com.acme.model.List`). It illustrates that a **same-named type in the current package** can shadow a module-imported-on-demand type, because lookup checks **declaration scopes**. Do not assume `List` here always means `java.util.List`.

If you genuinely want the standard collection, write:

```java
java.util.List<String> items =
        java.util.List.of("A", "B");
```

### 10.2. Nested Types and Type Parameters

A class declaring a nested type `Label`:

```java
import module java.base;
import module java.desktop;

public final class NestedWins25 {
    static final class Label {
        final String text;

        Label(String text) {
            this.text = text;
        }
    }

    public static void main(String[] args) {
        Label value = new Label("local");
        System.out.println(value.text);
    }
}
```

Here `Label` inside `NestedWins25` is a **nested type declaration**, not imported from AWT or the Class-File API. Lexical declaration scopes have their own shadowing rules.

A **type parameter** named `T` can also shadow an imported type of the same name within its scope. In real code, **choose meaningful names for nested types and type parameters** rather than intentionally reusing colliding names.

### 10.3. Cases Requiring Caution

- Two **single-type imports for different types** with the same simple name cause a compile error directly at the imports.
- A **same-package type** can shadow an **on-demand import**, whereas rules with single-type imports differ; consult the JLS when real declarations collide.
- **Lexical shadowing** has nothing to do with import line ordering.
- A variable named `List` can **obscure** a type name in certain expression contexts; that differs from two types colliding.

**Recommendation:** Avoid naming custom classes `List`, `Map`, `Element`, `Label`, or `Record` without a compelling reason, since those names are common and invite confusion as imports expand.

## 11. Static Imports and Module Imports Solve Different Problems

The statement:

```java
import module java.base;
```

lets the compiler recognize the **type `Math`**, without bringing `max` directly into scope.

```java
import module java.base;

public final class StaticIsDifferent25 {
    public static void main(String[] args) {
        System.out.println(Math.max(4, 8));
        // max(4, 8); // Invalid with module import alone.
    }
}
```

To call `max` by short name, you need:

```java
import static java.lang.Math.max;
```

Distinguish:

| Import Form | What It Selects |
| --- | --- |
| `import module java.base;` | Public top-level types in exported packages, on demand. |
| `import java.lang.Math;` | The single type `Math`. |
| `import static java.lang.Math.max;` | The static member `max`. |
| `import static java.lang.Math.*;` | Static members of class `Math`, on demand. |

**There is no `import static module java.base;`**. When mixing static imports with type or module imports, evaluate collisions according to **name kind and scope**; do not blindly apply the "package wildcard beats module import" rule to static members.

## 12. Type-Name Error or JPMS Error? Separate Before Fixing

Two errors can surface together after adding `import module`, yet **their causes are completely different**.

### 12.1. Ambiguity: Modules Are Accessible, Name Is Not Unique

```java
import module java.base;
import module java.desktop;

class ImportCollision {
    List values;
}
```

**Cause:** at least two accessible public types named `List` at the same on-demand precedence level. Fix with an **explicit import** or **FQN**.

### 12.2. Module Not Read: Missing `requires`

Suppose a **named module** has descriptor:

```java
module com.example.report {
    // Intentionally missing requires java.desktop;
}
```

and a Java source file in that module:

```java
package com.example.report;

import module java.desktop;

public final class UiMetadata {
    public static void main(String[] args) {
        System.out.println(java.awt.Label.class.getName());
    }
}
```

**Expected:** the compiler cannot import or read `java.desktop` when named module `com.example.report` does not read it. Per **JLS `7.5.5**, **module import requires the target module to be read by the current module**.

Fix the descriptor:

```java
module com.example.report {
    requires java.desktop;
}
```

**Do not try to fix readability with `import java.awt.Label;`**: a single-type import does not grant module access either.

### 12.3. Unexported Package or Non-Public Type

A module might contain `com.vendor.internal.Secret` without exporting `com.vendor.internal`. `import module com.vendor.lib;` **does not make that type accessible**.

- `requires`: governs **module readability**.
- `exports`: governs **compile-time access to public types in a package**.
- `opens`: governs **deep reflection access**, not type importing.
- `import module`: governs **type names in a source file**.

**Do not use `--add-exports`, `--add-opens`, or `--enable-preview` as a "universal fix"** for ambiguity. Those flags address unrelated concerns and can mask reliance on JDK internals.

### 12.4. Quick Triage

| Diagnostic (wording may vary across JDKs) | Primary Likelihood | First Action |
| --- | --- | --- |
| `reference to List is ambiguous` | Multiple type candidates share the name. | Add `import java.util.List;` or use FQN. |
| `reference to Element is ambiguous` | Multiple exports inside the same module. | Pick `javax.swing.text.Element` or parser `Element`. |
| `package ... is not visible` | Module not exported/read or access error. | Check module descriptor and module path. |
| `module not found` | Module missing from image or path. | Check `--module-path` / `java --list-modules`. |
| `cannot find symbol` | Missing import, typo, missing dependency. | Check type/package/module and compile classpath. |
| `class file has wrong version` | Runtime or compiler JDK is too old. | Check `java -version`, `javac -version`, `--release`. |
| `module imports are a preview feature` | Compiler is JDK 23/24 or older source level. | Target **JDK 25+ final** for new code; drop preview flags. |

## 13. Complete Lab Program for the Course

The file **`ImportCollisionLab25.java`** below demonstrates **all three choices in one program** without opening a real UI or requiring external libraries.

```java
import module java.base;
import module java.desktop;

// Explicitly choose the collection List and the AWT Label.
import java.util.List;
import java.awt.Label;

public final class ImportCollisionLab25 {
    private static List<String> names() {
        return List.of("Lan", "Minh", "An");
    }

    public static void main(String[] args) {
        List<String> data = names();

        // Both Labels can be referenced together.
        Class<?> uiLabel = Label.class;
        Class<?> bytecodeLabel = java.lang.classfile.Label.class;

        // Use FQN for AWT List when needed only once.
        Class<?> awtList = java.awt.List.class;

        System.out.println(data);
        System.out.println(uiLabel.getName());
        System.out.println(bytecodeLabel.getName());
        System.out.println(awtList.getName());
    }
}
```

On JDK 25+:

```bash
java --version
javac --version

javac --release 25 ImportCollisionLab25.java
java ImportCollisionLab25
```

Output:

```text
[Lan, Minh, An]
java.awt.Label
java.lang.classfile.Label
java.awt.List
```

### 13.1. Why Does the Example Avoid Constructing AWT Objects?

In **headless CI** environments, calling `new java.awt.Label()` or `new java.awt.List()` can fail because no graphics toolkit is available. Our lesson focuses on **type-name resolution**, so **class literals** let us inspect the resolved type without requiring a desktop session.

### 13.2. Compiling Successfully Does Not Mean It Runs on JDK 21

`import module` became **final in Java 25**, so this class **is unsuitable** for a `--release 21` baseline. For libraries supporting Java 21, keep traditional imports and avoid Java 24+ APIs such as `java.lang.classfile` in code targeting 21.

### 13.3. The Runtime Does Not Re-Select Imports

Once compilation resolves a type, bytecode uses symbolic references to the **exact fully qualified class/interface**. At runtime, the JVM **does not re-choose** `List` between `java.util` and `java.awt` based on import order. Type-name collisions are strictly a **compile-time source** concern.

## 14. Systematic Verification: Minimal Reproductions and Negative Tests

### 14.1. Creating Three Test Tiers

| Tier | Files | Expected |
| --- | --- | --- |
| **Positive** | `ClearList25.java`, `AwtLabel25.java`, `PackageImportWins25.java`, `ImportCollisionLab25.java` | Exit code `0`, right type selected. |
| **Negative** | `AmbiguousList25.java`, `AmbiguousLabel25.java`, `AmbiguousElement25.java` | `javac` returns **non-zero** exit code with name-ambiguity error. |
| **Negative at import** | `DuplicateSingleType25.java` | `javac` fails even though body never uses `List`. |
| **Negative wildcard** | `TwoPackageWildcards25.java` | Two equal-tier package wildcards collide. |
| **JPMS configuration** | `module-info.java` lacking `requires java.desktop;` | Compile error on module readability, **distinct from ambiguity**. |

### 14.2. Running a Negative Test in the Shell

```bash
# Negative case: compiler MUST fail.
javac --release 25 AmbiguousList25.java
```

In CI, evaluate the command's **exit code**. **A non-zero exit code is PASS for a negative test**, whereas exit code `0` is FAIL because ambiguous source was accepted unexpectedly.

Do not assert exact byte-for-byte diagnostic text like `reference to List is ambiguous`: phrasing can vary across compiler versions and vendors. The semantic expectation is **at least two valid type candidates sharing the simple name**.

### 14.3. Clean Builds Without Stale `.class` Files

If each example defines its own public class, save each in a matching `.java` file. When re-running repeatedly, use separate output directories or clean **your own test output directory** so stale class files from prior compilations are never reused.

Example:

```bash
javac --release 25 -d build/positive ClearList25.java
java -cp build/positive ClearList25
```

This demonstrates a demo directory **created by the learner**, not a command run on this repository. On Windows PowerShell, the single-line Java commands are identical.

### 14.4. Writing Assertions Instead of Only Eyeballing Output

An integration smoke test can assert:

```java
if (!java.util.List.class.getName().equals("java.util.List")) {
    throw new AssertionError("Unexpected type");
}
```

However, that assertion checks only an already explicit literal. For this lesson, a **negative compile test** directly proves **ambiguity**, while a positive compile test after adding a single-type import proves the compiler chose the intended name.

## 15. Build Tools and Language Level: Maven, Gradle, IDEs

Module imports are **not a library fetched from Maven Central**, but a **language feature finalized in JDK 25**. Code using `import module` therefore needs a **compatible compiler and source level**.

### 15.1. Maven 3: Setting `release=25`

Sample `pom.xml` excerpt:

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

This is an **illustrative POM snippet** requiring proper parent/project setup. Use an **organization-approved Maven, plugin, and JDK** and check the real toolchain:

```bash
mvn -version
mvn clean verify
```

If the repository includes a Maven Wrapper, invoke `./mvnw`. Never assume Maven uses the same JDK as your terminal solely because `JAVA_HOME` changed.

### 15.2. Gradle Kotlin DSL: Toolchain 25, Release 25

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

Run:

```bash
./gradlew --version
./gradlew clean test
```

The Gradle wrapper version must **support JDK 25**. A JDK 27 compiler can compile source targeting 25 via `--release 25`, though Gradle daemon and build plugins still require separate compatibility checks.

### 15.3. IDE Settings and Auto-Import

An IDE may:

- Automatically insert `import java.util.List;` when it detects two candidates.
- Replace wildcard imports with single-type imports per code style.
- Highlight ambiguous type names with red squiggles.
- Use an **outdated** language server/JDK parser that flags `import module` as a syntax error even while CI passes on JDK 25.

**The source of truth is a clean CI compiler build.** Ensure **IDE project language level = 25+**, the real build JDK is 25+, and the imported Gradle/Maven model matches.

### 15.4. Minimum Supported Runtime Remains a Separate Contract

If a public library must support JDK 21, you cannot put `import module` into a `--release 21` baseline. Keep:

```java
import java.util.List;
import java.nio.file.Path;
```

rather than forcing every client to upgrade JDKs merely to trim import lines.

**Do not use `--enable-preview --release 21` as a workaround**: a Java 25 feature is not a preview feature on Java 21.

## 16. Choosing Import Styles in Large Codebases

### 16.1. Decision Matrix

| Context | Often Good Choice | Why |
| --- | --- | --- |
| Java 25 demo using 10 types from `java.base` | `import module java.base;`, plus single-type imports on collisions. | Cuts boilerplate, keeps API teaching focused. |
| Multi-module Java 25 production app | Single-type imports or very selective module imports. | Improves clarity, minimizes name collisions. |
| Needs both `List` or `Label` types | Single-type for common one + FQN for the other. | Java has no import aliases. |
| Uses only one `List` | `import java.util.List;` | One unambiguous line is clearer than wildcards. |
| Heavy AWT usage plus module imports | `import java.awt.*;` if style guide allows, or explicit imports. | Package wildcard shadows module imports, yet can introduce other collisions. |
| Only `import module java.desktop;`, hits `Element` | `import javax.swing.text.Element;` | Resolves intra-module collision. |
| Library supporting JDK 17/21 | Traditional imports for target JDK. | Module-import grammar does not exist at older source levels. |
| Complex dependency/module graph | Higher explicitness in imports and `module-info.java`. | Imports never replace readability or export policies. |

### 16.2. Suggested Code Review Conventions

1. **Express intent:** reviewers should immediately see which `List` or `Label` is used.
2. **Avoid unnecessary module imports:** especially `java.desktop` in non-GUI code.
3. **Prefer single-type imports for common names:** `List`, `Element`, `Label`, `Date`.
4. **Re-check names after dependency or JDK upgrades:** newly exported public types expand candidates.
5. **Do not rely on import ordering:** sorting is cosmetic, not semantic.
6. **Never "fix" name ambiguity with JPMS flags:** `--add-exports` does not alter shadowing.
7. **Keep FQNs when two same-named types coexist in one file** to avoid confusion.
8. **Trust clean compiler diagnostics**, not just IDE quick-fixes.
9. **Never assume module import shortens static calls**: `Math.max` remains a qualified call.
10. **Target finalized JDK 25–27 APIs**, dropping Java 23-era preview flags.

## 17. Troubleshooting: From Error Message to Verification Question

| Symptom | Verification Question | Solution |
| --- | --- | --- |
| `reference to List is ambiguous` | Are both `java.util.List` and `java.awt.List` in on-demand imports? | Single-type `java.util.List` or FQN. |
| `reference to Label is ambiguous` | Are both `java.lang.classfile.Label` and `java.awt.Label` in scope? | Pick one via import or use FQN. |
| `reference to Element is ambiguous` | Only `java.desktop`, yet two exported `Element`s? | `import javax.swing.text.Element;` or FQN. |
| Two single-type `List` imports fail even unused | Did you directly import both `java.util.List` and `java.awt.List`? | Drop one import and use FQN where needed. |
| `List` unexpectedly resolves to AWT after `import java.awt.*;` | Package on-demand shadowed module import? | Add `import java.util.List;` to pick the collection. |
| Collision appears after JDK upgrade | Was a new public type exported with the same simple name? | Diff imports/APIs, add explicit import and tests. |
| `cannot find symbol` | Missing import, missing dependency, or inaccessible type? | Check package/module path and spelling. |
| `module not found` | Runtime image or module path lacks module? | Supply the module and test `--module-path`. |
| `package ... not visible` | Named module missing `requires` or provider missing `exports`? | Fix descriptor/exports architecturally. |
| Red in IDE yet `javac` passes | Outdated IDE grammar or language level? | Set JDK/source level 25+ and reimport project. |
| IDE claims `import module` needs preview | Toolchain stuck on JDK 23/24? | Switch to finalized JDK 25+, drop preview. |
| `--release 25` rejected | Compiler too old? | Check `javac --version` and Maven/Gradle toolchain. |
| Added `--enable-preview` yet `List` still ambiguous | Preview flag has no effect on import precedence. | Pick type with explicit import or FQN. |
| GUI code fails on headless CI | Does the test instantiate an AWT component? | Switch type-only tests to `.class` literals or use a dedicated UI test environment. |

**Exact wording of error messages can vary across vendors and patch levels.** Never build automation that depends on exact diagnostic prose; verify **compiler exit code, source line, and both fully qualified candidates**.

## 18. Practice Exercises by Difficulty

1. Open [JEP 476](https://openjdk.org/jeps/476), [JEP 494](https://openjdk.org/jeps/494), and [JEP 511](https://openjdk.org/jeps/511), noting first preview, second preview, and final milestones.
2. Run `BothImportsButNoConflict25.java`; explain why two module imports containing colliding names are not an error by themselves.
3. Run `AmbiguousList25.java`; identify both candidates and explain why generic type arguments do not help the compiler choose.
4. Add `import java.util.List;` to create `ClearList25.java`; verify compilation succeeds.
5. Reorder the import lines; prove the result does not follow a "last line wins" rule.
6. Run `AmbiguousLabel25.java`; verify `java.lang.classfile.Label` became final in JDK 24.
7. Run `AwtLabel25.java` and `ClassFileLabel25.java`; compare `Class.getName()` output.
8. Update `TwoLabels25.java` to use an FQN for the less frequent type.
9. Run `AmbiguousElement25.java` with `java.desktop` alone; explain intra-module collisions.
10. Select either `javax.swing.text.Element` or `javax.swing.text.html.parser.Element` using a single-type import.
11. Compile `DuplicateSingleType25.java`; why does it fail immediately even though the body never uses `List`?
12. Compile `PackageImportWins25.java` with `import java.awt.*;`; explain JEP 494's rule.
13. Add `import java.util.*;` to `PackageImportWins25.java`; what happens to `List`, and why?
14. Run `FullyQualified25.java`; demonstrate that both `List` types can appear in one file without aliases.
15. Name a nested class `Label`, distinguishing lexical shadowing from import-on-demand ambiguity.
16. Test `StaticIsDifferent25.java`; why doesn't `import module java.base;` allow calling `max(...)` unqualified?
17. Create a named module missing `requires java.desktop;`; distinguish a readability error from an ambiguity error.
18. Compile module-import source with `javac --release 21`; explain the minimum source-level requirement.
19. Set up a Maven/Gradle CI build with a JDK 25 toolchain; confirm the artifact runs on JDK 25/27.
20. Write positive and negative compilation tests checking exit codes instead of exact error strings.
21. Draft a code style rule mandating single-type imports for `List`, `Label`, and `Element`.
22. Evaluate why **adding a module import to a file** increases collision risk without **affecting class loading**.
23. Answer: if both `import java.util.List;` and `import java.awt.List;` appear, why won't reordering them fix the error?
24. Create a mock PR replacing `import module java.base;` / `java.desktop` with explicit imports; explain the reviewability vs boilerplate trade-off.
25. Read [JLS `7.5.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5) and locate the `Element` example, comparing it with your compiler results.

### Checklist Before Adopting `import module` in Production

- [ ] JDK **25+** compiler, `--release 25` or higher target, no preview enabled solely for module imports.
- [ ] Every imported module exists in the runtime image and is **readable** from named modules.
- [ ] Clearly distinguish **ambiguous simple names** from **module not found / package not visible**.
- [ ] Audited `List`, `Label`, `Element`, and other common simple names.
- [ ] On collisions, prefer an explicit **single-type import** for the target package.
- [ ] When both colliding types are needed, use an FQN for at least one or split classes.
- [ ] Never rely on **import line ordering** to resolve names.
- [ ] Never write two single-type imports for different types sharing a simple name.
- [ ] Never assume package wildcards are guaranteed collision-free.
- [ ] Understand the **type-import-on-demand shadows module imports** rule from JDK 24, finalized in JDK 25.
- [ ] Understand the distinction between **compile-time name resolution** and runtime module loading.
- [ ] Declare proper `requires`/`exports` in JPMS rather than bypassing with `--add-exports`.
- [ ] Never introduce Java 25 syntax into baseline sources targeting JDK 17/21.
- [ ] IDE language level and Maven/Gradle wrappers are compatible with JDK 25.
- [ ] Positive/negative compile tests run in clean CI.
- [ ] Headless CI avoids instantiating UI widgets merely to test type names.
- [ ] Code reviews confirm imports clarify types for readers rather than just shrinking line count.
- [ ] Consult the target JDK's JLS/Oracle guide whenever a new collision surfaces.

## 19. Official Sources and Key Takeaways

### 19.1. Specifications and Language Guides

- [Java Language Specification Java SE 25 — `7.5 Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5): distinguishes single-type, type-on-demand, static, and module imports.
- [JLS `7.5.1 — Single-Type-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.1): conflicts between two single-type imports and top-level declarations.
- [JLS `7.5.2 — Type-Import-on-Demand](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.2): `import package.*;` and candidate scope.
- [JLS `7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): module imports, readability, `Element` collision, and `List` resolution.
- [JLS `6.4 — Shadowing and Obscuring](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4): rules for same-named declarations.
- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `List` and `Label` cases, single-type and package-wildcard imports.
- [Oracle JDK 27 — Module Import Declarations](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html): current status guide.

### 19.2. JEPs and Supporting Tools

- [JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): JDK 23 first preview.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): JDK 24 and type-import-on-demand shadowing.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): finalized in JDK 25.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484): `java.lang.classfile.Label` in the API finalized in JDK 24.
- [Oracle JDK 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` and compiler flags.
- [Oracle JDK 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): current version, no preview needed for module imports.
- [Oracle Java SE 25 — `java.awt.List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/List.html), [`java.util.List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), [`java.lang.classfile.Label`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/Label.html): two colliding name pairs verifiable in Javadoc.

### 19.3. Conclusion

**Remember:** From **Java 25 (JEP 511 final)** onward, `import module M;` is official syntax supported across **JDK 26/27**, yet importing **many public top-level types from exported packages on demand** can trigger **simple-name collisions**. Combining `java.base` + `java.desktop` makes `List`/`Label` ambiguous; **`java.desktop` alone** can make `Element` ambiguous. When picking a type explicitly, prefer **`import java.util.List;`** or a **fully qualified type name**. From **JDK 24/JEP 494** onward, `import java.awt.*;` shadows module imports, though adding multiple package wildcards can still collide. **Two single-type imports for different types with the same name cause a compile-time error right at the imports**, and **import line order never dictates type selection**. Never confuse ambiguity with `requires`/`exports` issues or try to fix it with preview flags; consult the JLS, write unambiguous source, and run positive/negative compilation tests on **JDK 25+**.
