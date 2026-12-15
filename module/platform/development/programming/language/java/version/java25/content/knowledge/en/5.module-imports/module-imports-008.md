# Detecting Colliding Type Names and Choosing Explicit Imports to Resolve Them

## 1. Goal: Fewer Imports Without Sacrificing Clarity

**Module Import Declarations (JEP 511)** became an **official feature in Java 25**. A single line:

```java
import module java.base;
```

lets you use simple names for `public` types in packages exported by the `java.base` module, such as `List` (`java.util`), `Map` (`java.util`), `Stream` (`java.util.stream`), and `Path` (`java.nio.file`). It saves import statements for examples using many Java SE APIs or modules providing a unified API set.

However, when adding other modules, one simple name may refer to **multiple different types**. For example, `java.base` exports `java.util.List`, whereas `java.desktop` exports `java.awt.List`. If the code merely writes `List`, the compiler cannot guess which type you want.

The lesson **Detecting Colliding Type Names and Choosing Explicit Imports to Resolve Them** belongs to the **Module import** chapter of the **JAVA_VERSION_JAVA25** course module. The module introduces Java 25 features that remain useful today: compact source files, module imports, flexible constructor bodies, `ScopedValue`, the KDF API, AOT cache, JFR, and JDK upgrades. This lesson focuses **strictly on detecting and resolving name ambiguity under the Java 25 specification**, without teaching obsolete preview tricks.

After this lesson, learners can:

1. Explain what `import module M;` does and does **not** do.
2. Distinguish **two valid coexisting imports** from an **ambiguous type name at the site of use**.
3. Reproduce the `List` error from `java.util` and `java.awt`; also recognize `Label` and `Element` collisions.
4. Resolve conflicts with a **single-type import** (`import java.util.List;`), a **fully qualified type name** (`java.awt.List`), or intentional import narrowing.
5. Distinguish conflicts between two `single-type import` declarations (error right at declaration) from conflicts between two `module import` declarations (usually errors only when an ambiguous simple name is used).
6. Write compile-positive and compile-negative test cases with JDK 25 to safeguard import decisions.

> **Lesson boundary:** `java.awt` is used as a *compiler example* because it shares type names with `java.util` and `java.lang.classfile` in JDK 25. This **does not mean recommending AWT `List` for new UIs**. New business applications should usually pick the `java.util.List` collection; AWT types appear here solely to illustrate name-resolution rules that remain in effect.

## 2. Exact Semantics of `import module` in Java 25

### 2.1. Syntax and scope of applicability

```java
import module java.base;
import module java.sql;
```

The official syntax is `import module ModuleName;`. It is an **import-on-demand**: simple names of `public` top-level classes/interfaces in packages exported by the specified module to the current module can be used **when needed**.

Under JLS Java 25 §7.5.5, the import also includes `public` top-level types in packages exported by modules that the current module reads **via `requires transitive` relationships originating from the imported module**. For instance, importing `java.sql` can also pull in types from APIs that `java.sql` transitively requires, such as `java.xml` and `java.logging`.

What `import module` does **not** do:

- Does not turn a project into a **named module**; a project without `module-info.java` can still use module imports.
- Does not automatically add `requires M;` to `module-info.java`. When source belongs to a named module, the current module **must read** module M in the resolved graph; otherwise compilation fails.
- Does not grant access to **unexported** packages or package-private types of another module.
- Does not directly import `static` methods/fields like `import static`. For instance, `import module java.base;` does not make `emptyList()` callable by itself; still use `Collections.emptyList()` or a specific static import.
- Does not import every class from every module on the module path; only the specified module and readable/exported transitive portions per JLS semantics.
- Does not apply to every file in the project: each compilation unit has its **own** imports.

A module import is not an instruction to load all classes into RAM, nor does it force the JVM to initialize every class in the module. It changes **name scope** at compile time.

### 2.2. Working example when there are no colliding names

Create `FruitStats.java` on JDK 25:

```java
import module java.base;

public class FruitStats {
    public static void main(String[] args) {
        List<String> fruits = List.of("apple", "banana", "orange");
        Map<Integer, Long> counts = fruits.stream()
            .collect(Collectors.groupingBy(String::length, Collectors.counting()));

        System.out.println(counts);
    }
}
```

**Note:** `Collectors` is `java.util.stream.Collectors`, while `List`/`Map` are in `java.util`. `java.base` exports those packages, so the example needs no individual `import java.util.List;`, `import java.util.Map;`, or `import java.util.stream.Collectors;`.

```bash
javac --release 25 FruitStats.java
java FruitStats
```

Expected output represents a map grouped by length, such as `{5=1, 6=2}`. Do not rely on `HashMap` key print ordering when writing assertions; here we only verify compilation and execution succeed.

Comparing the traditional explicit style is also **valid and current**:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
```

**Module import is optional**, not a mandate to replace all specific imports. In production code with many contributors, single-type imports often aid code review and dependency reading.

### 2.3. Do not confuse with `module-info.java`

| Component | Example | Role |
|---|---|---|
| Module import | `import module java.desktop;` in source | Brings exported type names into scope for short-name usage |
| Module dependence | `requires java.desktop;` in `module-info.java` | Grants the named module permission to **read** `java.desktop` |
| Export | `exports dev.example.api;` | Exposes public types of a package outside the module |
| Ordinary type import | `import java.util.List;` | Selects **one** type by canonical name for `List` usage |
| Fully qualified name | `java.awt.List` | Pinpoints the exact type at the point of use |

In an **unnamed module** of a classpath demo, common Java SE modules may already be resolved/read. In a **named module**, if source imports `java.desktop` while `module-info.java` has no read edge to it, inspect `requires` and the module graph. Editing only the `import module` line does not fix a readability problem.

## 3. What Is Name Ambiguity and When Does It Become an Error?

Independent Java packages are allowed to contain types with the **same simple name**:

- `java.util.List` — collection interface.
- `java.awt.List` — UI component class in module `java.desktop`.
- `java.lang.classfile.Label` — Class-File API type belonging to `java.base`.
- `java.awt.Label` — UI component class in `java.desktop`.

These types differ in canonical name and semantics; they do not “overwrite” each other in the JVM. A collision arises only when source uses a **simple name** like `List` and on-demand imports introduce multiple equally eligible candidates.

```mermaid
flowchart TD
    A["import module java.base"] --> C["Candidate List: java.util.List"]
    B["import module java.desktop"] --> D["Candidate List: java.awt.List"]
    C --> E{"Source uses List"}
    D --> E
    E --> F["Compile error: reference to List is ambiguous"]
    F --> G["import java.util.List (select one type)"]
    F --> H["java.util.List and java.awt.List (full names)"]
```

### 3.1. Two module imports do not automatically cause an error

The following snippet is **valid** despite having colliding type names:

```java
import module java.base;
import module java.desktop;

public class NoAmbiguousUse {
    public static void main(String[] args) {
        System.out.println("Not using List or Label yet");
    }
}
```

Reason: on-demand declarations do not force the compiler to choose `List` if the code never mentions that name. Under the JLS, **using an ambiguous simple name** triggers the error at that use site.

### 3.2. Comparison with two single-type imports

By contrast, this is a **compile error right at the import section**:

```java
// INVALID — two single-type imports sharing the same simple name.
import java.util.List;
import java.awt.List;

class InvalidImports {}
```

JLS §7.5.1 specifies that two single-type imports for two different types with the same simple name in one compilation unit are an error. **The order of import lines does not decide a winner.** Moving `import java.awt.List;` lower or higher does not fix it.

Summary:

| Configuration | When Does It Error? | Fix |
|---|---|---|
| Two `import module` statements supplying different `List` types | When `List` is used without an explicit disambiguation rule | Single-type import of one type, or FQN |
| Both `import foo.List;` and `import bar.List;` | Immediately at the import section (two distinct types) | Import only one; use FQN for the other |
| Module imports without using colliding names | No error merely from the imports' presence | No fix needed |
| Single-type import `java.util.List` alongside two module imports | `List` resolves to `java.util.List` | Use FQN when `java.awt.List` is needed |
| Using both types via FQN | Does not rely on name simplification | Clearest when both appear together |

## 4. Experiment 1 — Reproducing the `List` Error Between `java.base` and `java.desktop`

### 4.1. Code intentionally failing compilation

Create `AmbiguousList.java`:

```java
// INVALID — lab test intentionally causing ambiguity.
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List<String> names = List.of("Java", "25");
}
```

Here there are two candidates: `java.util.List` and `java.awt.List`. Adding the generic `<String>` does not make `List` an automatic choice by the compiler; even though `java.awt.List` has no type parameters, name resolution is already ambiguous. Do not expect the compiler to guess from the initializer `List.of(...)`.

```bash
javac --release 25 AmbiguousList.java
```

The command **must fail**. The diagnostic may resemble:

```text
error: reference to List is ambiguous
  both interface java.util.List in java.util
  and class java.awt.List in java.awt match
```

Line wrapping and `^` caret placement vary by compiler patch. The goal is to spot the keyword `ambiguous` and the two canonical names, not to match the entire message verbatim.

### 4.2. Why is `import module java.base` enough to get `java.util.List`?

`java.base` contains `java.util` and provides `java.util.List`. `java.desktop` exports `java.awt` and provides `java.awt.List`. One import for each module brings the types into the same **on-demand** scope.

Important: **one module does not “replace” the other module**. If you choose to use `java.util.List` in code, the desktop module can still remain imported for `Frame`, `Graphics2D`, or other APIs. The goal is resolving the **specific colliding name**, not removing an entire module when the program needs it.

### 4.3. Reviewing the error with a repeatable process

1. Run `javac --release 25` using actual JDK 25.
2. Record the simple name reported (`List`) and the canonical names listed by the compiler.
3. Check which package/module each type belongs to and its role at the use site.
4. Pick the type according to **business semantics** (collection vs. UI component).
5. Apply single-type import/FQN or narrow imports, then recompile.
6. Add a test/CI check preserving the decision so later refactors do not regress.

The example uses AWT to create an easily verifiable collision; building new UIs on `java.awt.List` is not recommended.

## 5. Three Intentional Ways to Fix Import Errors

### 5.1. Recommended approach: single-type import to select `java.util.List`

When the actual job is storing a collection, state the type you use explicitly:

```java
// ResolvedList.java — VALID on Java 25.
import module java.base;
import module java.desktop;

// Precisely pick the collection type; single-type import takes precedence
// over same-named candidates brought in on demand by module imports.
import java.util.List;

public class ResolvedList {
    private final List<String> names = List.of("Java", "25");

    public static void main(String[] args) {
        var demo = new ResolvedList();
        System.out.println(demo.names);

        // If the AWT type is genuinely needed, write the canonical name:
        java.awt.List legacyUiComponentReference = null;
        System.out.println(legacyUiComponentReference);
    }
}
```

Here:

- `List` is no longer ambiguous: `import java.util.List;` is a **single-type import**.
- `import module java.desktop;` stays in place for other types when needed.
- `java.awt.List` can still be referenced by full name if actually needed; the example creates no UI component in a headless environment.
- Type imports do not alter the classpath/module graph and do not “remove” another module from the JVM.

Run:

```bash
javac --release 25 ResolvedList.java
java ResolvedList
```

A modern Java IDE should show you the canonical name of `List` via Go to Declaration. **Verifying with the compiler** remains the final step, because an IDE may have a different language level selected than the build script.

### 5.2. Clearest approach when both are needed: write fully qualified type names

```java
// BothLists.java — VALID.
import module java.base;
import module java.desktop;

public class BothLists {
    java.util.List<String> applicationNames =
        java.util.List.of("Java", "25");

    // Not instantiating a UI object here; only demonstrating two distinct types.
    java.awt.List awtWidget;
}
```

Depending on need, you can import one type and write the full name for the other. When a snippet genuinely uses **two same-named types** inside one method, writing `java.util.List`/`java.awt.List` inline is easiest to review.

Prefer FQN when:

- Both types appear side by side and are easy to confuse.
- Writing an adapter between two libraries with colliding names.
- Usage of the second type is tiny (one or two lines).
- You must confirm which API a snippet uses, especially for types sharing names with different meanings.

There is no import-aliasing syntax like `import ... as ...` in Java 25. Do not copy Kotlin or Python alias syntax into Java source.

### 5.3. Alternative approach: package-level import-on-demand can pick one side

Java 25 documentation lets package-level `type-import-on-demand` take precedence over names originating from `module import`. Example:

```java
// PackageOnDemand.java — VALID.
import module java.base;
import module java.desktop;

// Prioritizes types in package java.util for names colliding
// with types brought in by module imports.
import java.util.*;

public class PackageOnDemand {
    List<String> names = List.of("one", "two");
}
```

This **can resolve the conflict**, yet `import java.util.*;` is still on-demand and does not guarantee future name clashes will remain readable. When only one simple name collides, `import java.util.List;` is clearer. If you import both `java.util.*` and `java.awt.*`, those two package imports can put `List` right back into an ambiguous state.

**Practical selection rule:** use `import module` to cut boilerplate when a module's API is cohesive; when hitting one colliding name, use a **single-type import** or **FQN** at the point requiring disambiguation. Do not use blanket wildcards to mask an ambiguity without understanding where it came from.

### 5.4. Invalid approach: explicitly importing both same-named types

```java
// STILL INVALID despite "explicitly importing".
import module java.base;
import module java.desktop;
import java.util.List;
import java.awt.List;

class StillInvalid {}
```

Two `single-type imports` for different types with the same simple name cannot coexist. To use both, import one and write the FQN for the other, or use FQNs for both.

### 5.5. Better option in long-lived codebases: narrow the import scope

When a file needs broad APIs from `java.base` yet only 1–2 types from `java.desktop`, there is usually little benefit in importing all of `java.desktop`:

```java
import module java.base;
import java.awt.Frame;
import java.awt.event.WindowAdapter;

class WindowIntegration {
    Frame frame;  // Types used in the file are stated explicitly.
    List<String> data = List.of();
}
```

In files edited by many people, this helps **limit the namespace** capable of producing collisions. Keep module imports where simplification genuinely improves readability; do not treat it as a quota every file must meet.

## 6. Experiment 2 — The `Label` Type: Modern APIs Can Collide Too

It is not just `java.awt.List` vs. `java.util.List`: in Java 25, `java.base` provides the **Class-File API** containing interface `java.lang.classfile.Label` (official API since Java 24), while `java.desktop` has class `java.awt.Label`.

### 6.1. Code intentionally causing an error

```java
// AmbiguousLabel.java — INVALID.
import module java.base;
import module java.desktop;

public class AmbiguousLabel {
    Label label;
}
```

Because `Label` has at least two candidate types with different canonical names, the compiler reports `reference to Label is ambiguous`. Even if you intend to assign a specific value, name-resolution rules do not guess intent from the business domain.

### 6.2. When using the Class-File API

Explicitly select `java.lang.classfile.Label`:

```java
// ClassFileLabel.java — VALID.
import module java.base;
import module java.desktop;
import java.lang.classfile.Label;

public class ClassFileLabel {
    Label instructionLabel;
    java.awt.Label desktopLabel;
}
```

Here field `desktopLabel` only illustrates FQN and instantiates no AWT UI component. The `Label` type in the Class-File API marks a position in bytecode; it is **unrelated** to on-screen text labels.

### 6.3. If a UI label is needed instead of the Class-File API

Flip the import selection:

```java
import module java.base;
import module java.desktop;
import java.awt.Label;

class DesktopLabel {
    Label titleLabel;  // java.awt.Label
    java.lang.classfile.Label bytecodePosition;
}
```

This choice fits only when maintaining existing AWT code; it is not a suggestion to pick AWT for new UIs. The compiler exercise primarily shows that **identical type names do not imply identical purpose**.

## 7. Experiment 3 — Even a Single `import module` Can Cause Ambiguity

Many people assume name clashes happen only when importing **two** modules. JLS Java 25 §7.5.5 gives an example right **inside the single module `java.desktop`**:

- `javax.swing.text.Element` — interface for text document structure.
- `javax.swing.text.html.parser.Element` — class in the HTML parser.

Both are public types with simple name `Element`, in packages exported by `java.desktop`.

### 7.1. Failing code

```java
// AmbiguousElement.java — INVALID.
import module java.desktop;

public class AmbiguousElement {
    Element element;
}
```

The error still occurs where `Element` is used even though only one module is imported.

### 7.2. Selecting one exact type

```java
// ResolvedElement.java — VALID.
import module java.desktop;
import javax.swing.text.Element;

public class ResolvedElement {
    Element swingDocumentElement;
    javax.swing.text.html.parser.Element parserElement;
}
```

If processing **DOM XML** in a modern system, the type you usually need is `org.w3c.dom.Element`, not either Swing type. In that case, declare the API actually used intentionally:

```java
// XmlElement.java — VALID on JDK 25.
import module java.xml;
import module java.desktop;
import org.w3c.dom.Element;

public class XmlElement {
    Element xmlNode;                         // org.w3c.dom.Element
    javax.swing.text.Element swingTextNode; // Only when integrating Swing.
}
```

The example explains the principle of **importing to reflect the data kind**, rather than choosing based on short class names. `org.w3c.dom.Element` remains standard for DOM XML in a modern JDK; no separate DOM library is required to compile this example.

### 7.3. Comparison table of the three collisions

| Simple Name | Distinct Types | Selection Context |
|---|---|---|
| `List` | `java.util.List` / `java.awt.List` | Business collection / AWT UI (illustrative) |
| `Label` | `java.lang.classfile.Label` / `java.awt.Label` | Java Class-File API / AWT UI |
| `Element` | `javax.swing.text.Element` / `javax.swing.text.html.parser.Element` / `org.w3c.dom.Element` | Swing text / HTML parser / XML DOM |

All of these types can coexist in Java 25. **The name-collision illustrations remain valid and applicable**, while library choices for new code must rest on business and architectural requirements rather than which short name the compiler happens to permit.

## 8. Name Resolution: Understand Precedence, Do Not Learn “Reorder” Tricks

### 8.1. Name sources that can coexist

A short type name in a source file can come from:

1. A type or nested type declared directly within that scope.
2. A type in the current package.
3. Single-type imports (e.g., `import java.util.List;`).
4. Type-import-on-demand (e.g., `import java.util.*;`).
5. Single-module imports (e.g., `import module java.base;`).
6. Implicit imports defined by the JLS, such as `java.lang.*`.

The exact rules are **scope, shadowing, and obscuring** in the JLS rather than a flat linear order applied regardless of context. For instance, a local type and a single-type import sharing a name in the same compilation unit can cause an **error right at the declaration** rather than always picking the local type automatically. Therefore, do not treat this list as an algorithm deciding every case.

### 8.2. Most important rules to remember

| Rule | True / False | Explanation |
|---|---|---|
| “Two `import module` lines that both contain `List` always error immediately” | False | Errors only when ambiguous `List` is used without disambiguation |
| “`import java.util.List;` resolves `List` across two module imports” | True | Specific single-type import shadows module-import-on-demand candidates |
| “`import java.util.*;` can resolve a colliding name from a module import” | True, conditionally | Type-import-on-demand can shadow module imports, though multiple wildcard packages can still be ambiguous |
| “Adding `import java.awt.List;` alongside `import java.util.List;` fixes it” | False | Two single-type imports with the same simple name for different types cause a compile-time error |
| “Swap two imports to pick the one written last” | False | Java has no ‘last import wins’ rule |
| “FQN `java.util.List` always clarifies which type is used” | True, if module/package is accessible | FQN specifies canonical name; still requires valid module readability and export |
| “Compiler inspects the generic argument and picks `java.util.List`” | False | Does not use intent-guessing heuristics to pick types |
| “A single module import never creates ambiguity” | False | `java.desktop` contains both `Element` types |

### 8.3. When a type is declared in your own package

Suppose a project defines `dev.example.List`. When a class in the same package writes `List`, it may refer to that internal type rather than `java.util.List` brought in by a module import. That is why overly generic domain class names like `List`, `Date`, `Element`, or `Logger` should be avoided unless clearly meaningful.

Example:

```java
// package dev.example; — illustrative, not the same file
package dev.example;
import module java.base;

class List {} // Internal name shadows an on-demand imported type with the same simple name.
class Example {
    List internalList;               // dev.example.List
    java.util.List<String> names;   // Explicitly specifies Java collection
}
```

This is a different shadowing case from two single-type imports. Do not add `import java.util.List;` into a source file that already declares a top-level `List` with the same name if it causes a declaration clash; when needing Java collections, use `java.util.List` or rename the internal type.

### 8.4. Do not use `import static` to resolve type collisions

`import static java.util.Collections.emptyList;` lets you call the `emptyList()` method; it **does not select** the `List` interface. If the error is `reference to List is ambiguous`, inspect type imports/FQNs rather than adding random static imports.

Static-imported member types have their own rules in the JLS, which is an advanced case. For this lesson, the goal is conclusively identifying the referenced **top-level type**.

## 9. Module Readability, Module Path, and Non-Ambiguity Errors

Module import also relates to **module readability**. Not every error appearing near `import module` is caused by colliding simple names.

### 9.1. Classpath/unnamed module case

An ordinary Java file without `module-info.java` can run the `java.base` and `java.desktop` examples on JDK 25:

```bash
javac --release 25 ResolvedList.java
java ResolvedList
```

The examples use standard Java SE modules and exported public packages. If an error reports module `M` not found, verify the JDK/toolchain, how the module is placed on the module path, and whether that module was resolved before concluding it is a name clash.

### 9.2. Named modules require `requires` per the graph

In a named module, `import module java.desktop;` does **not** replace `requires java.desktop;`.

Example layout:

```text
src/
  dev.example.importlab/
    module-info.java
    dev/example/importlab/ImportsDemo.java
```

`module-info.java`:

```java
module dev.example.importlab {
    requires java.desktop;
}
```

`ImportsDemo.java`:

```java
package dev.example.importlab;

import module java.base;
import module java.desktop;
import java.util.List;

public class ImportsDemo {
    public static void main(String[] args) {
        List<String> values = List.of("ready", "jdk-25");
        System.out.println(values);

        // No need to instantiate UI in a headless environment.
        java.awt.List uiList = null;
        System.out.println(uiList);
    }
}
```

`java.base` is **implicitly required** by every named module other than `java.base` itself; you do not need to declare `requires java.base;` manually. `java.desktop` must be read via `requires java.desktop;` when used in the example named module.

A simple way to compile a `module-source-path` project:

```bash
javac --release 25 \
  --module-source-path src \
  -d out \
  src/dev.example.importlab/module-info.java \
  src/dev.example.importlab/dev/example/importlab/ImportsDemo.java

java --module-path out \
  --module dev.example.importlab/dev.example.importlab.ImportsDemo
```

With Gradle/Maven, structure sources per plugin conventions and use the project's JPMS compile tasks; you do not need to force teams to type the long command above. On Windows PowerShell, write the `javac` arguments on one line rather than using Bash backslash line continuations.

**Key takeaway:** `import module` only selects how type names are referenced; `requires` controls readability of other modules. Fixing a name collision with `import java.util.List;` does not grant access to `java.desktop` if the dependency is missing.

### 9.3. Errors easily confused with ambiguous type names

| Message / Symptom | Nature | What to Check |
|---|---|---|
| `reference to List is ambiguous` | Two types share the simple name | Choose single-type import or FQN |
| `package ... is not visible` | Package not exported or current module does not read target module | `module-info.java`, `exports`, `requires` |
| `module not found: M` | Module not supplied/resolved properly | Module path, JDK, dependencies, and module name |
| `package ... does not exist` | Missing library or wrong package/type | JDK API/docs, classpath/module path |
| `cannot find symbol: List` | No valid type in lookup scope | Appropriate type import, package, module exports |
| `a type with the same simple name is already defined by the single-type-import of ...` | Two single-type imports or conflicting type declaration | Do not import two different types with the same simple name |
| `invalid flag: --release 25` or `release version 25 not supported` | Toolchain/`javac` does not support target 25 | Use JDK 25 / compiler supporting Java 25 |
| IDE shows errors while `javac` 25 passes | IDE project language level/plugin index out of sync | Sync IDE with build, JDK, and project model |

Do not add `--add-exports` or `--add-opens` solely to fix `reference to ... is ambiguous`. Those options address separate encapsulation/reflection/module-access issues and do not disambiguate colliding types; indiscriminately opening internal JDK APIs also creates maintenance risk.

### 9.4. The case of `import module java.se;`

`java.se` is an **aggregator module**: it exports no packages directly yet has `requires transitive` to many Java SE modules. Importing `java.se` can expose a file to very many public types and increase simple-name collision risk.

In classpath/unnamed-module applications, Oracle Java 25 instructs adding `--add-modules java.se` when using `import module java.se;`, because `java.se` is not in the default root modules set of the unnamed module:

```java
// WideImport.java — very wide scope example, not recommended by default.
import module java.se;
import java.util.List;

class WideImport {
    List<String> names = List.of("Java 25");
}
```

```bash
javac --release 25 --add-modules java.se WideImport.java
```

In a named module, `requires java.se;` is required if the module design genuinely depends on the aggregator module. **Do not choose `java.se` just to avoid writing a few import lines**: the wider the import, the higher the chance of collision. Use it only when it is an intentional contract dependency.

## 10. Choosing Import Styles Based on Real-World Complexity

No single style rule fits every source file. Weigh the number of APIs used, collision density, likelihood of change, and module boundary requirements.

| Situation | Preferred Option | Why |
|---|---|---|
| Educational example using many types from `java.base` | `import module java.base;` | Concise, fits JEP 511 |
| Production file using 2–4 types from one package | Single-type imports | Clear dependencies, easy to review and automate |
| A module import creates one isolated clash | Add `import canonical.Type;` | Minimal intervention |
| Same file needs two types with the same simple name | Import one, write FQN for the other; or FQN for both | Unambiguous during maintenance |
| New library with multiple exported packages and cohesive API | Consider module import, check `requires`/exports | Uses module boundary as API grouping |
| Named module needing another module | `requires M;` alongside sensible imports | Import does not replace module readability |
| Many wildcards break after a version upgrade | Narrow down to specific imports | Reduces namespace and impact of added APIs |
| Internal package/type with overly generic name (`List`, `Label`) | Rename domain type if API ownership permits | Avoids shadowing commonly used Java types |

### 10.1. For critical team files

A practical convention could be:

1. Prefer `single-type import` for API/domain types that need clear identification.
2. Allow `module import` in integration/demo layers using many types from the same public API.
3. When the IDE reports `ambiguous reference`, pick the type by **actual data source**; fix via explicit import rather than scattering FQNs for every type.
4. Do not use overly broad wildcards or module imports merely to cut line count.
5. When upgrading JDK or library versions, run compile/tests to catch new public types that might collide with previously unique simple names.
6. Align formatter, IDE auto-import, and build scripts so an “Optimize Imports” run does not accidentally reintroduce ambiguity.

Using module import is **stable syntax in Java 25**, not a preview feature. Still, code must compile with `--release 25` or the matching language level. If a project still targets Java 21, you cannot put `import module` into main source solely because a developer's machine runs JDK 25.

## 11. Gradle/Maven Integration and Automated Verification

### 11.1. Using JDK 25 and release 25

Gradle Kotlin DSL example:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

With JDK 25, Gradle **9.1+** supports Java 25 toolchains; use the Gradle Wrapper and compatible plugins. If code includes `module-info.java`, verify the project compiles on the proper module path.

A comparable Maven project can use the property:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

paired with compatible Maven Compiler Plugin and Maven Toolchains Plugin versions to select the JDK 25 compiler; `mvn -version` only reports the JDK running Maven, not necessarily the compiler JDK chosen by toolchains.

**Do not enable `--enable-preview`** for JEP 511 in Java 25: module import declarations are final. If a project cannot raise its language level to 25, continuing with traditional `import foo.Bar;` is completely valid and stable.

### 11.2. Compile-negative and compile-positive testing

Create a lab directory *outside the production project* with standalone files:

```text
module-import-lab/
  negative/
    AmbiguousList.java
    AmbiguousLabel.java
    AmbiguousElement.java
  positive/
    ResolvedList.java
    ClassFileLabel.java
    ResolvedElement.java
    BothLists.java
```

Run `javac --release 25` on each file individually. **Do not compile all files together in one command** if classes collide in name or contain intentional error cases.

Bash example:

```bash
# Positive cases: must compile successfully.
mkdir -p out
javac --release 25 -d out positive/ResolvedList.java
javac --release 25 -d out positive/ClassFileLabel.java
javac --release 25 -d out positive/ResolvedElement.java

# Negative cases: failure is the expected outcome.
if javac --release 25 -d out negative/AmbiguousList.java; then
  echo "FAIL: AmbiguousList unexpectedly compiled"
  exit 1
else
  echo "PASS: AmbiguousList rejected as expected"
fi
```

For negative cases, checking the exit code alone **is not enough** to confirm the failure was due to an ambiguous name; inspect the diagnostic for `ambiguous` and the expected canonical names, or else the test might “false-pass” due to a missing module or wrong JDK.

Example expected outcomes:

| File | Compile Status | Reason |
|---|---|---|
| `AmbiguousList.java` | FAIL (intentional) | `java.util.List` / `java.awt.List` |
| `AmbiguousLabel.java` | FAIL (intentional) | `java.lang.classfile.Label` / `java.awt.Label` |
| `AmbiguousElement.java` | FAIL (intentional) | Two `Element` types from `java.desktop` |
| `ResolvedList.java` | PASS | `import java.util.List;` |
| `BothLists.java` | PASS | Both types use full names |
| `ClassFileLabel.java` | PASS | `import java.lang.classfile.Label;` |
| `ResolvedElement.java` | PASS | `import javax.swing.text.Element;` |

In real project CI, you can keep a dedicated test asserting compiler diagnostics or keep only positive tests while treating negative examples as learning documentation. Never place intentionally uncompilable source inside the application's `src/main/java`.

### 11.3. Checking through an IDE

IntelliJ IDEA, Eclipse, or VS Code Java support for Java 25 may offer an “Import class” quick-fix. Before accepting it, check the **fully qualified type** and owning module: the same name `List` could be either a collection or an AWT widget.

Signs the IDE picked the wrong one:

- `List<String>` errors because the IDE picked `java.awt.List`.
- `Label` has unexpected methods because the class differs from `java.lang.classfile.Label`.
- Auto-importing two different types with the same name creates a duplicate single-type-import error.

Use **Go to Definition**, then confirm with `javac`/Gradle/Maven. IDE auto-import is a helper suggestion, not the final authority.

## 12. Fast Diagnostic Workflow When the Compiler Reports `ambiguous`

```mermaid
flowchart TD
    A[Compiler reports ambiguous type name] --> B[Read type name and canonical names in diagnostic]
    B --> C{Do both types share the simple name?}
    C -->|No| D[Check other errors: module visibility, syntax, classpath]
    C -->|Yes| E{Need only one type in the file?}
    E -->|Yes| F[Add single-type import for the right type]
    E -->|No| G[Import one type; use FQN for the other]
    F --> H[Compile with JDK 25 --release 25]
    G --> H
    H --> I{Still failing?}
    I -->|Yes| J[Check duplicate single imports, local types, readability]
    I -->|No| K[Run tests, inspect code review/CI]
```

Four questions to ask in order:

1. **Which name is ambiguous?** `List`, `Label`, `Element`, or a domain type name?
2. **Which type must it actually be?** Determine from the API, not import order.
3. **Can it be selected via one single-type import?** If a second type is still used, use FQN for that one.
4. **Is the error in name resolution or module accessibility?** If `module not read` or `package not visible`, fix module configuration and dependencies rather than imports alone.

## 13. Practice Exercises and Acceptance Criteria

### Exercise A — `List` collision

1. Create `AmbiguousList.java` with the two `import module` statements from Section 4.
2. Run `javac --release 25`; record the error message and the two canonical names.
3. Add `import java.util.List;` and recompile.
4. Change the field to `java.util.List<String>` and add a `java.awt.List` field; recompile.
5. Explain why both module imports remain valid even though `List` is no longer ambiguous.

### Exercise B — Distinguishing Class-File API `Label`

1. Use `import module java.base;` and `import module java.desktop;`, then declare `Label mark;`.
2. Confirm the compile error.
3. Choose `import java.lang.classfile.Label;` and keep `java.awt.Label` with an FQN on another field.
4. Write one sentence explaining the completely different meanings of the two types.

### Exercise C — One module import can still cause an error

1. Use only `import module java.desktop;`.
2. Declare `Element element;` and observe the error.
3. Fix it with `import javax.swing.text.Element;` and compile.
4. When the real requirement is DOM XML, switch to `import org.w3c.dom.Element;` and declare `import module java.xml;` / the appropriate module dependency.

### Exercise D — Application with `module-info.java`

1. Create named module `dev.example.importlab` with `requires java.desktop;`.
2. Compile the `ImportsDemo` demo on the module path using JDK 25.
3. Try removing `requires java.desktop;` in a copy to observe the module readability error.
4. Restore `requires` and verify `import java.util.List;` fixes the `List` ambiguity.
5. Clearly state how a **readability error** differs from a **simple-name error**.

### Exercise E — Choosing suitable imports for production code

For a file using `List`, `Map`, `Stream`, and `Path`, present two options:

- `import module java.base;` if the file uses multiple packages of `java.base`.
- `import java.util.List;`, `import java.util.Map;`, `import java.util.stream.Stream;`, and `import java.nio.file.Path;` to state APIs explicitly.

Pick one option according to a project convention without claiming one form is universally superior in every situation. Then intentionally add `java.desktop` and explain how you prevent ambiguity from arising.

### Passing checklist

| Criterion | Evidence |
|---|---|
| Correct Java 25 | `java --version` and `javac --version` or toolchain/release 25 |
| Understands JEP 511 | Explains `import module` on-demand import and its scope |
| Reproduces error | Compiler shows `List` or `Label` has two canonical names |
| Selects single-type import | `import java.util.List;` makes the simple name unambiguous |
| Uses FQN when both needed | Both `java.util.List` and `java.awt.List` appear without error |
| Identifies single-module clash | `Element` from `java.desktop` explained accurately |
| Distinguishes JPMS dependency | `requires` not confused with `import module` |
| Negative/positive tests | Error case genuinely fails on ambiguity; fixed cases pass compilation |
| No preview misuse | JEP 511 on Java 25 uses no `--enable-preview` |
| Maintainable knowledge | Import convention does not obscure intended APIs |

## 14. Official References and Scope of Applicability

Exercises are based on rules **finalized in Java 25**, applicable to modern Java codebases. Do not use preview-enabling instructions from earlier experimental JDKs for JEP 511.

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): goals, design, and finalization status in Java 25.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): examples for `java.awt.List`/`java.util.List`, `Label`, package imports, and fixing ambiguity.
- [Java Language Specification SE 25 — §7.5.1 Single-Type-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.1): error when two single-type imports share a simple name for different types.
- [Java Language Specification SE 25 — §7.5.2 Type-Import-on-Demand Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.2): rules for package wildcard imports.
- [Java Language Specification SE 25 — §7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): module import semantics, `requires transitive`, `List` and `Element` errors.
- [Java Language Specification SE 25 — §7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `exports`, and module readability.
- [Oracle Java 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release 25` and module path options.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java 25 toolchains and compatible Gradle Wrapper.
- [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): verifies JEP 511's final status compared to preview features.

*Reference date: 2026-11-27.* When a project upgrades its JDK or adds new modules/dependencies, recompile and review simple names that may have been added to APIs. Explicit imports and FQNs remain the stable way to resolve type collisions, even now that `import module` is an official language feature of Java 25.
