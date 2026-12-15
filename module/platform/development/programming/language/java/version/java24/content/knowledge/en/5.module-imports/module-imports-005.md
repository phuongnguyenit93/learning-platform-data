# Resolving Colliding Type Names and Precedence of Single-Type, On-Demand, and Module Imports

## 1. Why Does `import module` Easily Cause Name Collisions?

In Java 24, `import module M;` enables using **short names for public types** in packages exported by module `M` and modules read through appropriate `requires transitive` relationships. For example, `import module java.base;` brings into lookup scope types in `java.util`, `java.util.stream`, `java.util.concurrent`, `java.lang.classfile`, and many other packages exported by `java.base`.

That broad scope is useful when exploring newer JDK APIs, yet it also causes types with the **same simple name** to appear together. Java does not guess which type "makes more sense" from constructor, generic, or assignment context: if multiple declarations have the same precedence and are not shadowed, using the short name may **fail to compile**.

Real-world examples in JDK 24:

| Short Name | First Type | Second Type | Source |
| --- | --- | --- | --- |
| `List` | `java.util.List` (collection interface) | `java.awt.List` (AWT UI component) | `java.base` and `java.desktop` |
| `Label` | `java.lang.classfile.Label` (interface in the **standard Class-File API** since JDK 24) | `java.awt.Label` (AWT UI component) | `java.base` and `java.desktop` |
| `Element` | `javax.swing.text.Element` | `javax.swing.text.html.parser.Element` | Two packages both exported by `java.desktop` |

Even a **single** `import module java.desktop;` can cause a conflict on `Element`: you do not need to import two modules to encounter an error.

### Feature Still Applicable Today

Module imports are **JEP 494 – Module Import Declarations (Second Preview)** in **Java 24**, following their initial preview in Java 23 (JEP 476). The rule that **package on-demand imports shadow module imports** was an important change added in Java 24. Starting in **Java 25**, `import module` **became an official feature (JEP 511)** without significantly changing the precedence rules taught here.

Therefore, knowledge of resolving name conflicts **remains valuable** on JDK 25 and later. If **a specific project/assignment compiles with JDK 24**, you must enable Java 24 previews; for new development on currently supported LTS JDKs such as Java 25, use the standard syntax without enabling preview just for `import module`. Java 24 is an older non-LTS release and should not be chosen by default for long-term production systems.

## 2. Three Kinds of Imports and Their Scope of Impact

| Kind | Syntax | Type Names Brought into Search Scope | Example |
| --- | --- | --- | --- |
| **Single-type import** | `import p.Type;` | One specific type, with a fully qualified canonical name | `import java.util.List;` |
| **Type-import-on-demand** | `import p.*;` | Accessible types directly within **one package** or named type | `import java.awt.*;` |
| **Single-module import** | `import module M;` | Public types in packages exported by the module to current code and through appropriate transitive dependencies | `import module java.desktop;` |

Distinguish some commonly confused concepts:

- `import java.util.*;` does **not** automatically import subpackages `java.util.concurrent` or `java.util.stream`. By contrast, `import module java.base;` covers packages exported by `java.base`, including those.
- `import module M;` is a **source-file import declaration** for using short type names; it **does not replace** `requires M;` in `module-info.java`. Code in a named module must still be able to *read* module `M`; packages and types must also satisfy `exports` and accessibility rules.
- All three import forms are scoped to the **compilation unit (source file)** containing them; imports of one file are not automatically inherited by another Java file.
- `import module` does not bring static methods/fields into scope like `import static ...`. If you want to write `PI` instead of `Math.PI`, an appropriate static import is still required.
- Importing multiple types with the same name via **on-demand/module imports** does not necessarily cause an error; an error occurs when a short name cannot be unambiguously resolved at its point of use.

## 3. Precedence Rules When Type Names Collide

For the regular imports covered in this lesson, the easiest way to remember is:

```text
  single-type import:      import java.util.List;
             ↓ higher precedence than
  type-import-on-demand:   import java.awt.*;
             ↓ higher precedence than
  single-module import:    import module java.base;

  Multiple candidates at the same level, with no shadowing declaration:
              → ambiguous name → compile-time error at usage site
```

Key rules in **JLS 24, §6.4.1 – Shadowing**:

1. **Single-type imports shadow type-on-demand and module imports** of the same name. For example, `import java.util.List;` makes `List` mean `java.util.List` even when `import java.awt.*;` and `import module java.desktop;` are present.
2. **Type-import-on-demand shadows module imports** of the same name. For example, `import java.awt.*;` makes `List` mean `java.awt.List` when conflicting with `java.util.List` brought in via `import module java.base;`.
3. **Two type-import-on-demand declarations from different packages do not shadow each other**: `import java.awt.*;` plus `import java.util.*;` leaves `List` ambiguous unless a stronger selection exists.
4. **Two module imports do not resolve each other either**: `import module java.base;` plus `import module java.desktop;` gives `List` two candidates. The order of the two import lines does not determine the outcome.
5. **Types in `java.lang` generally take precedence over same-named types only imported via a module**: in an ordinary compilation unit, the language always implicitly includes `import java.lang.*;`, which is a form of type-import-on-demand.

These are **type-name shadowing rules**. Do not apply the three-tier table mechanically to cases involving **locally declared types, nested types, type parameters, single-static imports**, or field/variable names; Java's other scoping rules still apply.

| Scenario in the same file | Resolution for `List` |
| --- | --- |
| Only `import module java.base;` | `java.util.List` |
| `import module java.base;` and `import module java.desktop;` | Ambiguous between `java.util.List` and `java.awt.List` when using the name `List` |
| Above two modules + `import java.util.List;` | `java.util.List`, due to single-type import |
| Above two modules + `import java.awt.*;` | `java.awt.List`, because package on-demand takes precedence over module |
| Above two modules + `import java.util.*;` | `java.util.List`, because package on-demand takes precedence over module |
| Above two modules + **both** `import java.awt.*;` and `import java.util.*;` | Still ambiguous when using `List`: two package on-demand imports at the same level |
| `import java.awt.*;` and `import java.util.List;` | `java.util.List`, because single-type takes precedence over package on-demand |
| Both `import java.awt.List;` and `import java.util.List;` | **Error directly at the import declaration**, because two distinct single-type imports have the same short name |

**There is no precedence based on import line position.** Moving `import java.util.*;` before `import java.awt.*;` or vice versa does not eliminate the conflict.

## 4. Example 1 – Two Modules Causing a `List` Collision Error

Create **`ModuleConflict.java`**:

```java
import module java.base;
import module java.desktop;

public class ModuleConflict {
    public static void main(String[] args) {
        List names = null; // ERROR: List is ambiguous
        System.out.println(names);
    }
}
```

Here `java.base` exports `java.util` and `java.desktop` exports `java.awt`. When the compiler sees **`List`**, both `java.util.List` and `java.awt.List` match by *name*.

Compile with JDK 24:

```shell
javac --enable-preview --release 24 ModuleConflict.java
```

The program **does not compile**; exact message text may vary by compiler version, but the essence is *reference to List is ambiguous*. Changing `List names = null` to `List<String> names` **is not** a valid way to resolve the conflict: Java does not use generic arguments to pick imports automatically.

To fix it, deliberately choose one of three approaches:

1. **Single-type import** for the `List` used most frequently.
2. **Type-import-on-demand** for the preferred package when multiple related types are involved.
3. **Fully qualified name** right at the site where both types are needed.

## 5. Example 2 – Single-Type Import Beats Both On-Demand and Module Import

File **`SingleTypeWins.java`**:

```java
import module java.base;
import module java.desktop;
import java.awt.*;         // on-demand: includes java.awt.List
import java.util.List;     // single-type: explicitly picks java.util.List

public class SingleTypeWins {
    public static void main(String[] args) {
        List<String> fruits = List.of("apple", "banana");
        java.awt.List widget = null; // the other type, written in full

        System.out.println(fruits);
        System.out.println("widget = " + widget);
    }
}
```

Run with JDK 24:

```shell
javac --enable-preview --release 24 SingleTypeWins.java
java --enable-preview SingleTypeWins
```

Output:

```text
[apple, banana]
widget = null
```

Explanation: although `import java.awt.*;` also puts the name `List` into search scope and the module imports can supply both types, **`import java.util.List;` shadows the other candidates**. Where the AWT type is needed, `java.awt.List` can still be written with its fully qualified name if the module/package grants access.

## 6. Example 3 – Package On-Demand Beats Module Import

File **`PackageOnDemandWins.java`**:

```java
import module java.base;
import module java.desktop;
import java.awt.*;

public class PackageOnDemandWins {
    public static void main(String[] args) {
        List awtList = null;      // java.awt.List
        Label awtLabel = null;    // java.awt.Label

        java.util.List<String> values =
                java.util.List.of("one", "two");

        System.out.println(List.class.getName());
        System.out.println(Label.class.getName());
        System.out.println(values);
    }
}
```

```shell
javac --enable-preview --release 24 PackageOnDemandWins.java
java --enable-preview PackageOnDemandWins
```

Expected output:

```text
java.awt.List
java.awt.Label
[one, two]
```

**Why is this a signature Java 24 example?**

- `java.awt.List` and `java.awt.Label` come from `import java.awt.*;`; both shadow the `List` and `Label` provided by module imports.
- `java.util.List` comes from `java.base`; `java.lang.classfile.Label` also comes from `java.base` and is part of the **official Class-File API in Java 24**. The two `Label` types serve completely different purposes.
- The line `java.util.List.of(...)` uses a fully qualified name to pick the collection, whereas `List.class` here **is AWT List**.
- The example only references AWT types via null variables and `.class`, so it does not create a GUI window; it can be run for learning on headless machines.

Watch out for a common trap: if after `import java.awt.*;` you write `List<String> values = ...`, the compiler treats `List` as the **non-generic `java.awt.List`**, and reports a type error. Fix this by using `java.util.List` or adding `import java.util.List;`.

### `java.lang` Is Also Imported On Demand

For an ordinary source file, Java implicitly acts as if `import java.lang.*;` is present. Therefore, names in `java.lang`, such as `String` and `System`, continue to work and carry **package on-demand shadowing precedence** over colliding names imported solely via a module import. You do not need to add `import java.lang.*;` manually.

## 7. Example 4 – Two Package On-Demand Imports Remain Ambiguous

File **`TwoPackagesConflict.java`**:

```java
import java.awt.*;
import java.util.*;

class TwoPackagesConflict {
    List items; // ERROR: java.awt.List or java.util.List?
}
```

In this case, **no module import is involved**, yet a conflict still occurs. Two package on-demand imports have equal precedence for `List`. Adding `import module java.base;` **does not** resolve the error because module imports sit at a lower precedence tier.

Fixed file:

```java
import java.awt.*;
import java.util.*;
import java.util.List; // explicit selection

class TwoPackagesConflict {
    List<String> items = List.of("A", "B");
    java.awt.List uiList;
}
```

**Another case to distinguish:** if you declare two different single-type imports simultaneously such as:

```java
import java.util.List;
import java.awt.List; // ERROR even if List is never used
```

the compiler reports an error directly on the import lines. That is a key difference from **multiple module/on-demand imports**, which only become an error at the site of an ambiguous short-name reference.

## 8. Special Cases and Limits of the Precedence Rules

### 8.1. Types Declared Directly in the Source File

If a file has a **top-level declaration** named `List` alongside `import java.util.List;`, that is a **declaration-time conflict**, not solved by a "local type wins" rule:

```java
import java.util.List;

class List { } // ERROR: single-type import and top-level type share the same name
```

Conversely, if only `import module java.base;` or `import java.util.*;` is present, a `List` type declared by the package/source itself can shadow types brought in by on-demand imports within the corresponding scope.

### 8.2. Nested Types and Static Imports

Member/nested types declared in a closer enclosing scope can shadow imported type names. `import static SomeType.NestedType;` has its own rules for single-static imports. According to JLS 24, **`import static SomeType.*;` can also shadow same-named types coming from a module import**. Therefore, the precedence table in section 3 is a summary **for the three main import forms** in this lesson, not Java's entire name resolution algorithm.

### 8.3. A Single Module Can Contain Multiple Same-Named Types

`import module java.desktop;` can bring both `javax.swing.text.Element` and `javax.swing.text.html.parser.Element` into search scope. To specify unambiguously, add:

```java
import module java.desktop;
import javax.swing.text.Element; // pick the Swing text interface

class ElementExample {
    Element element; // javax.swing.text.Element
    javax.swing.text.html.parser.Element htmlParserElement;
}
```

Do not assume `import module` guarantees "one type per name."

### 8.4. Module Readability and Exported Packages

`import module M;` does **not** bypass the encapsulation boundaries of the Java Platform Module System:

- Only accessible `public` types in suitably exported packages are imported by short name.
- If the code is in a **named module**, the imported module must be in the set of modules **readable** by the current module; still manage `requires` in `module-info.java` according to dependency design.
- For code in the **unnamed module** (no `module-info.java`), the standard JDK usually includes the Java SE modules needed for examples; certain aggregator modules such as `java.se` must be explicitly added to the resolved module set.
- Module imports **do not add packages to the classpath/module-path**, do not add build dependencies, and do not automatically open access to internal packages.

For example, `import module java.se;` enables referencing Java SE APIs from transitive dependency modules, but when used in the **unnamed module**, `--add-modules java.se` is normally needed because `java.se` is not in the default root module set:

```shell
javac --enable-preview --release 24 --add-modules java.se App.java
java --enable-preview --add-modules java.se App
```

The template above applies to **JDK 24 and when the code actually contains `import module java.se;`**, with `App.java` as the corresponding file/program name. In real projects, prefer minimal module dependency declarations and explicit imports where name collisions are likely.

## 9. Workflow to Fix `reference to X is ambiguous`

When the compiler reports an ambiguous type name:

1. **Read the two (or more) qualified names** in the error message, e.g., `java.awt.List` and `java.util.List`.
2. **Identify the import source** of each candidate: single-type, `package.*`, `module`, default `java.lang`, or a declaration in your own code.
3. **Apply the shadowing rules properly**: single-type beats type-on-demand, type-on-demand beats module; check whether multiple candidates tie at the same level.
4. **Choose by domain intent**: for collections pick `java.util.List`; for AWT widgets pick `java.awt.List`. Never rely on import ordering.
5. **Fix with a specific import or fully qualified name** if both types must coexist in one file. Then recompile.
6. **Be explicit about compiler version**: if running on Java 24, enable preview for that version; if upgraded to Java 25+, use the standard feature and retest the code.

### Quick Troubleshooting Table

| Error or Symptom | Common Cause | Solution |
| --- | --- | --- |
| `reference to List is ambiguous` | `java.util.List` and `java.awt.List` appear from two modules or two on-demand packages | `import java.util.List;` or fully qualified `java.awt.List`/`java.util.List` |
| `reference to Label is ambiguous` | `java.awt.Label` and `java.lang.classfile.Label` across two modules | Single-type import the chosen type, or write the fully qualified name |
| `type List does not take parameters` | `List` is resolving to `java.awt.List` instead of `java.util.List` | Select `java.util.List` via single-type import or qualified name |
| Duplicate/simple name conflict right at `import` | Two single-type imports for different types with the same short name | Remove one import; use a fully qualified name for the other type |
| `module M is not read by the current module` | Module import lacks read permission on the target module | Declare `requires M;` if in a named module; check module graph and build config |
| `import module` fails with preview disabled on JDK 24 | Java 24 requires the preview flag | `javac --enable-preview --release 24 ...`; verify IDE configuration |
| IDE recognizes `import module` but Gradle/Maven fails | Differing JDK/toolchain, language level, or compiler flags | Synchronize compiler, release, preview, and runtime across IDE and build/CI |

## 10. Version-Appropriate Testing and Upgrading

Run `SingleTypeWins.java` or `PackageOnDemandWins.java` in **JDK 24**:

```shell
javac --enable-preview --release 24 SingleTypeWins.java
java --enable-preview SingleTypeWins
```

From **JDK 25 onward**, `import module` is standard Java syntax; for examples not using other preview features:

```shell
javac SingleTypeWins.java
java SingleTypeWins
```

Across both versions, **the shadowing rules from Java 24 are retained**. Do not try using a JDK 25 compiler with `--enable-preview --release 24` to "re-enable" JDK 24 previews: Java only supports enabling previews of the active compiler's own version. For reproducible Java 24 testing, use JDK 24 itself or a build environment pinned to that exact version.

Self-check questions:

1. With `import module java.base; import module java.desktop;`, where is `List` resolved from? **Undetermined (ambiguous)** until a disambiguating declaration is added or a qualified name is written.
2. Add `import java.awt.*;` to the two modules above—what type is `List`? **`java.awt.List`**.
3. Next add `import java.util.List;`—what type does `List` become? **`java.util.List`**, due to the single-type import.
4. With `import java.util.*; import java.awt.*;`, does the compiler pick the earlier or later line? **No**; `List` remains ambiguous when used by short name.
5. Can both `List` types be used in a single class? **Yes**, by using a single-type import for one type and the fully qualified name for the other, or by qualifying both.

## Official Reference Documentation

- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): preview status and changes in JDK 24.
- [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): practical examples of `List`, `Label`, import precedence, and resolution techniques.
- [Java 24 JLS preview — Module Import Declarations, sections 6.4.1 and 7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): basis for shadowing rules and module import scope.
- [Java 24 JLS — sections 7.5.1 and 7.5.2](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.5): rules for single-type, type-on-demand, and duplicate declaration errors.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) and [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): official feature from Java 25, without significant changes to the rules above.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): enabling preview at compile time and runtime on the matching JDK.
