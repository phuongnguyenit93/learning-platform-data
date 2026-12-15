# Distinguishing `import module`, Package Imports, and `import static`

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Import module.
>
> **Objective:** distinguish importing a single type, importing types by package, importing exported types from a module, and importing `static` members; choose syntax matching the target JDK while managing name collisions, readability, and JPMS constraints.
>
> **Adoption note (November 29, 2026):** `import module ...;` was introduced in **Java 23 as a preview** (JEP 476), continued in preview in **Java 24** (JEP 494), and became a **standard feature in Java 25** (JEP 511). On JDK 25/26/27, you can use the standard syntax **without `--enable-preview`** for module imports alone. `import java.util.List;`, `import java.util.*;`, and `import static ...;` are long-standing, stable Java mechanisms that continue to work. In modern projects, compile against the **minimum JDK/runtime you must support**, rather than defaulting to JDK 23 preview syntax.

## 1. Four Forms of `import` Solve Four Different Needs

Java organizes code at different levels:

~~~text
Module: java.base
   ├── package java.util
   │      ├── type List
   │      └── type Map
   ├── package java.time
   │      └── type LocalDate
   └── package java.util.stream
          ├── type Stream
          └── type Collectors

Type: java.lang.Math
   ├── static method max(...)
   └── static field PI
~~~

Crucially, a `package` contains types, a `module` contains packages, and a `static member` belongs to a class or interface. These are **different layers**; sharing the keyword `import` does not give them the same effect.

| Syntax | Unit Brought into Simple-Name Scope | Usable Examples | What It Does Not Do |
| --- | --- | --- | --- |
| `import java.util.List;` | **One explicitly named type** | `List.of(...)` | Does not bring `Map` or `ArrayList` into scope |
| `import java.util.*;` | **Accessible types** in package `java.util` (*on demand*) | `List`, `Map`, `ArrayList` | Does not bring `Stream` from `java.util.stream` |
| `import module java.base;` | **Public top-level types** from packages exported by `java.base` and accessible exports via `requires transitive` | `List`, `LocalDate`, `Stream` | Does not directly import `max`, `PI`; does not replace `requires` |
| `import static java.lang.Math.max;` | One **static member name** of a specified type | `max(2, 5)` | Does not import `List` or other methods of `Math` |
| `import static java.lang.Math.*;` | **Accessible static members** of `Math` on demand | `max(2, 5)`, `PI` | Does not import packages or all classes of a module |

In Vietnamese, "import package" is commonly used to refer to `import java.util.*;`, yet **Java has no `import package java.util;` statement**. Standard grammar uses `import packageOrTypeName.*;` (type-import-on-demand), while `import java.util.List;` is a *single-type import*.

**Shared characteristic:** all of these imports provide convenience during **compile-time name resolution** within a compilation unit (the corresponding source file). They do not copy source code, eagerly load every class into the JVM, download dependencies, or turn an inaccessible API into an accessible one.

Specification source: [JLS Java SE 27 `7.5 — Import Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5).

## 2. Importing One Type: `import java.util.List;`

When you know the exact class you need, place its full name after `import`:

~~~java
import java.time.LocalDate;
import java.util.List;

public class SingleTypeExample {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        LocalDate date = LocalDate.of(2026, 11, 29);
        System.out.println(names + " | " + date);
    }
}
~~~

Explanation:

- `import java.util.List;` lets you write `List` instead of `java.util.List` in **this file**.
- `import java.time.LocalDate;` lets you write `LocalDate`.
- `java.lang.String` and `java.lang.System` are implicitly imported in ordinary Java files (along with other public types of `java.lang`); neither `java.util` nor all of `java.base` is implicitly imported in ordinary files.
- Imports do not automatically apply to other Java files in the same package; each compilation unit declares its own imports.

Without an import, you can always use the **fully qualified name** (when the module/package/type is accessible), for example:

~~~java
java.util.List<String> names = java.util.List.of("Lan", "Minh");
~~~

**When to use:** production source code, public APIs, classes with colliding type names, or wherever dependencies should be obvious in code review. This is typically the most readable choice when relatively few types are used.

## 3. Importing a Package On Demand: `import java.util.*;`

The `*` in a type-import-on-demand means public, accessible types of the **named package** can be referenced by simple name when needed by the compiler:

~~~java
import java.util.*;
import java.time.*;

public class PackageImportExample {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        names.add("Minh");
        LocalDate date = LocalDate.of(2026, 11, 29);
        System.out.println(names + " | " + date);
    }
}
~~~

`java.util.*` provides `List`, `ArrayList`, `Map`, `Set`, and so on if accessible; `java.time.*` provides `LocalDate`. **There is no recursive subpackage import.**

Typical mistake:

~~~java
import java.util.*; // Does NOT bring java.util.stream.Stream into scope

class MissingStream {
    Stream<String> values; // Error: Stream cannot be found without its own import
}
~~~

Fix using either form:

~~~java
import java.util.stream.Stream; // One specific type
// Or: import java.util.stream.*; // Types in the subpackage
~~~

Dots in a package name do not make `java.util.stream` a **member type** of `java.util`. Likewise, `import java.util;` is **invalid** because `java.util` is a package, not a type.

**Further distinction:** `import java.util.Map.*;` (when used) is a type-import-on-demand from a **type** `Map`, importing its accessible **member types**; it is not equivalent to `import java.util.*;` and does not import static methods through that syntax alone.

**When to use:** example files, labs, or source files using many classes from a single package. In long-lived maintained codebases, single-type imports generally make origins clearer and reduce name collisions.

## 4. Module Import: `import module java.base;`

### 4.1. Standard Rules from Java 25

Syntax:

~~~java
import module java.base;
~~~

According to [JLS Java SE 27 `7.5.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5.5), a *single-module-import declaration* imports **on demand** the **public top-level classes/interfaces** in:

1. Packages that the named module **exports to the current module**.
2. Packages exported by other modules that the current module **reads by virtue of reading the module named in the import** (typically via `requires transitive`, potentially across multiple steps).

It does not create module readability on its own; the module must be **readable** by the compilation unit, and the package must be **exported** to the appropriate scope. An unexported package (or one exported only to a different module) does not become accessible simply via an `import module` statement.

For `java.base`, many standard packages such as `java.util`, `java.time`, `java.nio.file`, and `java.util.stream` are exported. Thus one module import can replace **multiple** package-import lines at the top of a file.

~~~java
import module java.base;

public class ModuleExample {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh"); // java.util.List
        LocalDate date = LocalDate.of(2026, 11, 29); // java.time.LocalDate
        Path file = Path.of("notes.txt");            // java.nio.file.Path
        Stream<String> stream = names.stream();      // java.util.stream.Stream

        System.out.println(stream.count() + " | " + date + " | " + file);
    }
}
~~~

This example uses public types from **multiple packages inside `java.base`** without listing `java.util.*`, `java.time.*`, `java.nio.file.*`, and `java.util.stream.*` individually.

Limits to understand:

- There is no `import module *;`; you must specify a **module name**.
- It does not import every module in the JDK; `java.base` and `java.desktop` are separate modules.
- It does not import `static` members like `Math.max` for bare calls like `max(...)`; for that you still use `import static`.
- It does not let code compiled with `--release 25` automatically run on JDKs **earlier than Java 25**; bytecode and runtime must be compatible.
- It grants no access to unexported internal packages or `private`/package-private members.
- It does not apply imports across other Java source files: each compilation unit has its own import scope.

### 4.2. Module Import and Package Import Have Different Boundaries

To use `List`, `LocalDate`, and `Stream`:

~~~java
// Approach A: single-type imports — explicit about every type used
import java.util.List;
import java.time.LocalDate;
import java.util.stream.Stream;

// Approach B: package imports — still must list each package
import java.util.*;
import java.time.*;
import java.util.stream.*;

// Approach C: module import — covers all exported packages
import module java.base;
~~~

All three approaches make those simple names usable, yet **Approach C has the widest collision surface**. Adding a large module import can introduce type-name ambiguity even though the source file looks shorter.

### 4.3. Example: `java.sql` and `requires transitive`

The JLS also specifies importing packages reachable via **readability from `requires transitive` dependencies** of the imported module.

For instance, `java.sql` has transitive dependencies on modules containing related APIs (such as `java.logging` and `java.xml`). Inside a compilation unit permitted to read `java.sql`:

~~~java
import module java.sql;

class SqlRelatedTypes {
    Connection connection;   // java.sql.Connection
    Logger logger;           // java.util.logging.Logger
    Document document;       // org.w3c.dom.Document
}
~~~

This snippet illustrates **compile-time types** (no database runs). `import module java.sql;` brings in exported packages from transitive dependencies; it is not merely `import java.sql.*;`.

In a **named module** application, `import module java.sql;` alone **will not** replace declaring the dependency in `module-info.java`. For example:

~~~java
module com.example.dbclient {
    requires java.sql;
}
~~~

paired with a source file in that module containing `import module java.sql;`. `requires java.sql` establishes dependency/readability, whereas `import module java.sql` merely lets you write the types by simple name. With third-party Java modules, transitively read modules must also export their packages to the proper consumer.

### 4.4. `java.se` Is Useful Under Specific Conditions

The `java.se` module aggregates transitive dependencies across standard modules without exporting packages directly. The statement:

~~~java
import module java.se;
~~~

can bring many public Java SE types into scope through modules readable via `java.se`. However, on the classpath / in the unnamed module, `java.se` **is not always a default resolved root module**; [Oracle's Java 25 guide](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) passes `--add-modules java.se` for this scenario.

If you plan to use `import module java.se;` in an example or project, verify the **module graph** and `javac`/`java` arguments; replacing all project imports with an overly broad import is not recommended when unnecessary.

## 5. `import static` Targets Members of a Type

`import static` differs from both type imports and module imports. It brings accessible **static fields**, **static methods**, and **static member types** of a class or interface into simple-name scope.

### 5.1. Selecting Individual Members

~~~java
import java.util.List;
import static java.lang.Math.max;
import static java.lang.System.out;
import static java.util.List.of;

public class StaticImportExample {
    public static void main(String[] args) {
        List<String> names = of("Lan", "Minh");
        out.println(names);
        out.println(max(2, 5));
    }
}
~~~

In this example:

- `import java.util.List` brings the **type `List`** into scope.
- `import static java.util.List.of` brings the **static method `of(...)`** into scope.
- `import static java.lang.System.out` brings the **static field `out`** into scope.
- `import static java.lang.Math.max` brings the **static method `max(...)`** into scope.

You cannot write `import static java.util.*;` to static-import members of every class in a package. After `import static` must come a **specific type name** followed by a member name or `.*`.

### 5.2. Selecting All Accessible Static Members of a Type

~~~java
import static java.lang.Math.*;

public class MathExample {
    public static void main(String[] args) {
        double radius = 2.0;
        System.out.println(PI * radius * radius);
        System.out.println(max(3, 8));
    }
}
~~~

`import static java.lang.Math.*;` **does not** import instance methods of other classes or the entire `java.lang` package; it takes only accessible static members from `Math`.

**Production practice:** selective static imports (such as `assertEquals` in tests, `Collectors.joining` in stream pipelines, or `Math.max`) keep code concise. If static imports from multiple types introduce identically named methods, keep qualifiers explicit to avoid confusion.

### 5.3. Combining Module Import and Static Import

Because they solve two different tasks, **they can be combined safely when there are no name conflicts**:

~~~java
import module java.base;
import static java.lang.Math.max;
import static java.util.stream.Collectors.joining;

public class CombinedImports {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        String value = names.stream().collect(joining(", "));
        LocalDate date = LocalDate.of(2026, 11, 29);
        System.out.println(value + " | " + date + " | " + max(3, 8));
    }
}
~~~

Output:

~~~text
Lan, Minh | 2026-11-29 | 8
~~~

`List` and `LocalDate` come from the **module import**; `max` and `joining` come from **static imports**. Without the two static imports, you would have to write `Math.max(3, 8)` and `Collectors.joining(", ")`. Even though `import module java.base;` brings the types `Math` and `Collectors` into scope, it **does not** bring those types' methods directly into scope.

## 6. Name Collisions When Importing Multiple Modules or Packages

### 6.1. The `List` Case

`java.util.List` is an interface and `java.awt.List` is a class. Both are public, residing in different packages and modules:

~~~java
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List values; // Compile error: List has multiple meanings
}
~~~

`java.base` exports `java.util` and `java.desktop` exports `java.awt`, so two types have the simple name `List`. This is a **compile-time** error, not an error discovered only at runtime. Importing entire modules shortens files at the cost of higher collision risk.

**Approach 1 — explicitly choose which type takes precedence:**

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class ExplicitList {
    List<String> values = List.of("Lan", "Minh");
}
~~~

**Approach 2 — use fully qualified names at the point of use:**

~~~java
import module java.base;
import module java.desktop;

public class QualifiedList {
    java.util.List<String> names = java.util.List.of("Lan", "Minh");
    java.awt.List widgets; // Type declaration only; creates no UI
}
~~~

The JLS specifies that a **single-type-import** resolves collisions with module imports. A specific **type-import-on-demand** can also shadow a type from a module import under shadowing rules, though a single-type import generally communicates intent more clearly.

### 6.2. Ambiguity Can Happen Even with a Single Module

Example from JLS `7.5.5: with only `import module java.desktop;`, the name `Element` can refer to either `javax.swing.text.Element` or `javax.swing.text.html.parser.Element`. Thus **even a single module** can export multiple packages containing types with the same simple name.

Mitigations: import the specific type, use the fully qualified name, or narrow scope with a package import where suitable. **Java has no `import X as Y` alias syntax** found in some other languages.

### 6.3. Import Order Is Not a Precedence Mechanism

Swapping the order of `import module java.desktop` and `import module java.base` will not make either type "win". Name resolution rules depend on import kind, scope, and shadowing under the JLS—**not** on line order.

If a conflict involves static methods such as `max(...)` from multiple types, check overload resolution and call with a qualifier (`Math.max(...)`) to state intent clearly; do not apply type-shadowing rules mechanically to every static method.

## 7. `import module` Does Not Replace `requires` or `exports`

In the Java Platform Module System (JPMS), these three statements serve independent roles:

| Construct | Where Placed | Meaning |
| --- | --- | --- |
| `requires foo.bar;` | `module-info.java` | Application module depends on / reads module `foo.bar` |
| `exports com.example.api;` | `module-info.java` | Allows other modules to access public APIs of that package |
| `import module foo.bar;` | Java file import declaration | Brings accessible types from exported packages of that module into **the file's simple-name scope** |

Library example:

~~~java
module com.example.library {
    exports com.example.library.api;
    // Package com.example.library.internal is not exported.
}
~~~

Consuming application:

~~~java
module com.example.app {
    requires com.example.library;
}
~~~

In a source file of `com.example.app`:

~~~java
package com.example.app;

import module com.example.library;

class App {
    // Can use public top-level types in
    // com.example.library.api if names are unambiguous.
    // Cannot use internal types merely via import module.
}
~~~

In the code above, `import module` **grants no access** to `com.example.library.internal`, does not replace `requires`, and does not alter the library's `exports`. `opens` is a separate mechanism primarily for runtime reflective access; it does not mean a package is exported for compile-time access to public types.

For classpath applications lacking `module-info.java`, files belong to the **unnamed module**; they can still use `import module` from JDK 25 onward once the target module is resolved and readable. `--add-modules` may be required for modules not resolved by default. For named modules, the standard practice is declaring explicit `requires` in the descriptor.

## 8. How This Feature's Status Changed Across Releases

| JDK | `import module ...;` | How to Compile and Run |
| --- | --- | --- |
| **21 LTS** | Syntax **not supported** | Use traditional imports (`import type/package/static`) |
| **23** | **First Preview**, [JEP 476](https://openjdk.org/jeps/476) | Historical reproduction only: exact JDK 23 `javac/java` with `--enable-preview` and release 23 |
| **24** | **Second Preview**, [JEP 494](https://openjdk.org/jeps/494) | Exact JDK 24 with release 24 preview flags |
| **25 LTS** | **Standard**, [JEP 511](https://openjdk.org/jeps/511) | Compile `--release 25` on a supporting compiler, no preview flags needed |
| **26/27** | Continues as **standard syntax** | Use per target JDK's `JLS`; test with actual compiler/runtime |

**Do not carry Java 23 preview flags into JDK 25/27.** Java 25 standardized the syntax; if source uses module imports and you try compiling for Java 21 via `--release 21`, the compiler must reject it. `--release N` governs language syntax, APIs, and class-file target—it does not "downgrade" syntax introduced in Java 25 into Java 21 syntax.

As for **class files tied to Java 23 preview** (typically `major 67, minor 65535`), a Java 25/27 JVM cannot load them directly even with preview enabled on the newer JVM. Update the source to **standardized syntax** and recompile. This is a bytecode compatibility rule, distinct from the fact that imports themselves do not execute at runtime as class-loading commands.

### A Note on Compact Source Files (Java 25+)

In **compact source files / implicitly declared classes** standardized in Java 25, the JLS specifies that public top-level types from packages exported by `java.base` are implicitly imported as if `import module java.base;` were present. This keeps small examples concise. **Do not extend that broad implicit import to ordinary class sources**; ordinary classes still implicitly import only `java.lang.*`, not `List` from `java.util`.

## 9. Hands-On Practice on JDK 25 or Later

From a fresh practice directory, create `CombinedImports.java` per Section 5.3. Check your compiler:

~~~bash
java --version
javac --version
javac --help
~~~

Compile with JDK 25 or newer targeting Java 25:

~~~bash
javac --release 25 CombinedImports.java
java CombinedImports
~~~

On Windows PowerShell, the two commands are identical:

~~~powershell
javac --release 25 CombinedImports.java
java CombinedImports
~~~

Expected output:

~~~text
Lan, Minh | 2026-11-29 | 8
~~~

Inspect bytecode if desired:

~~~bash
javap -verbose CombinedImports
~~~

An ordinary class compiled with `--release 25` has `major version: 69`, `minor version: 0`. **25+** JVMs can read that format; Java 21 or 23 JVMs cannot read major version 69. Class-file acceptance alone does not guarantee all dependencies/APIs match—run tests on the target runtime.

Verification checks:

1. Replace `import module java.base;` with the three single-type imports `java.util.List`, `java.time.LocalDate`, and the imports needed for each type used.
2. Keep `import static` and run again; compare output.
3. Remove `import static java.lang.Math.max;` to observe `cannot find symbol` on `max`, then change `max(3,8)` to `Math.max(3,8)`.
4. Add `import module java.desktop;` and switch to unqualified `List` without a single-type import to observe ambiguity; then restore `import java.util.List;`.
5. Run `javac --release 21 CombinedImports.java` on JDK 25/27 and explain the source-level error rather than trying to add a preview flag as a workaround.

If the project uses Maven or Gradle, configure a **JDK 25+ toolchain** and target Java 25 for sources using standard module imports; verify both the build JVM and test JVM. In Maven, `maven.compiler.release=25` sets only the compiler target (and requires a sufficiently recent compiler JDK). In Gradle, configure `JavaLanguageVersion.of(25)` with `options.release.set(25)`, using a Gradle Wrapper compatible with the chosen JDK. Do not assume the terminal's `JAVA_HOME` is also the test JVM.

## 10. Common Errors and Fixes

| Symptom | Possible Cause | Appropriate Action |
| --- | --- | --- |
| `import module java.base;` not recognized | JDK older than 23, or JDK 23/24 without preview enabled | For new projects use JDK 25+ and release 25+; for legacy labs use the exact preview JDK |
| `--enable-preview` rejected with `--release 23` on JDK 27 | Preview applies only to `javac`'s current release, not historical previews | Use standard syntax targeting 25+, or real JDK 23 if reproducing history |
| `List is ambiguous` | Multiple module/package imports expose simple name `List` | Add `import java.util.List;` or use the full name |
| `cannot find symbol: Stream` after `import java.util.*;` | Type lives in subpackage `java.util.stream` | Add `import java.util.stream.Stream;` or `import java.util.stream.*;` |
| `cannot find symbol: max` after `import module java.base;` | Module import brings the type into scope, not static method `max` | Use `Math.max(...)` or `import static java.lang.Math.max;` |
| Module `foo.bar` not found / not read | Module missing from module path, unresolved, or descriptor lacks `requires` | Declare proper `requires`, module path/`--add-modules`, and verify module graph |
| Type belongs to module but is inaccessible | Package not exported to caller or type is not public | Use exported public APIs; inspect module descriptor, avoid internal packages |
| Compiles with `--release 25` but fails on Java 21 runtime | Runtime cannot read major version 69 or lacks API | Upgrade supported runtime or rewrite source for Java 21 and target 21 |
| Static-importing all of `Math.*` makes names unclear | Multiple static methods/constants share similar names | Use explicit static imports or `Math.method(...)` |
| Swapping import order remains ambiguous | Import order does not determine precedence | Pick an explicit single-type import or use a fully qualified name |

## 11. Choosing Imports in Real Projects

1. **Libraries/public APIs that must support Java 21:** use stable `import type/package/static`, keeping source compatible with `--release 21`; do not introduce `import module` merely because developers have JDK 27 installed.
2. **Java 25+ applications using many public types across packages of one module:** `import module` can reduce boilerplate, especially in examples, tools, and code working with a cohesive module API.
3. **Large source files with colliding type names or strict dependency review:** prefer **single-type imports**; use module imports when the broader scope genuinely helps without hurting clarity.
4. **Frequently called static methods/constants:** consider selective `import static`; if callers become hard to trace, write `Type.method(...)`.
5. **JPMS projects:** declare proper `requires` in `module-info.java` and use only packages that are `exports`; `import` is not access permission.
6. **Java 23/24 only for historical testing:** isolate preview jobs separately; never ship class files tied to old previews expecting them to run unchanged on newer JDKs—update source, recompile, and retest on the target version.

## 12. Self-Check Exercises

### Exercise A — Three Ways to Import Types

Write a program using `List`, `LocalDate`, and `Stream`. Swap imports sequentially through single-type, package-on-demand, and module import; build a table comparing import line counts, required compiler target, and collision risk. Verify that `import java.util.*` is insufficient for `Stream`.

### Exercise B — Distinguishing Types from Static Members

Use `import module java.base;` and call `max(3, 8)` directly. Why does it fail? Add `import static java.lang.Math.max;`, then try replacing it with `Math.max(3, 8)` to explain how Java resolves members.

### Exercise C — Name Collisions

Add both `import module java.base;` and `import module java.desktop;`. Use unqualified `List`. Record the compiler message. Fix it with `import java.util.List;` and explain why the order of the two module imports does not matter.

### Exercise D — JPMS

Suppose `module com.example.app` contains `import module com.example.library;`, yet the library does not export the package holding the type you want to use. Why does it fail? State the requirements on the module graph, both sides' `module-info.java`, and type visibility.

### Exercise E — Standardization Across Releases

Given a Java file using `import module java.base;`, determine the validity of `javac --release 21`, `javac --release 25` on JDK 27, and `javac --enable-preview --release 23` on JDK 23; explain the differences between Java 23 preview and standardized Java 25.

### Self-Check Questions

- How do `import java.util.List;` and `import java.util.*;` differ in scope?
- Why doesn't `import java.util.*;` import `java.util.stream.Stream`?
- Does `import module java.base;` bring static method `Math.max` into scope as `max`?
- Which other modules can `import module java.sql;` import types from, and how is `requires transitive` involved?
- Can `import module` replace `requires` in JPMS?
- Can you access an unexported `internal` package using `import module`?
- Why is `List` ambiguous when both `java.base` and `java.desktop` are imported?
- In which JDK did module imports become standard? Is Java 23's preview flag still needed on JDK 27?
- When should you use a static import versus keeping the `Math.max` qualifier?

## 13. Official Documentation

- [JEP 476 — Module Import Declarations (Preview), Java 23](https://openjdk.org/jeps/476): initial introduction milestone.
- [JEP 494 — Module Import Declarations (Second Preview), Java 24](https://openjdk.org/jeps/494): second preview.
- [JEP 511 — Module Import Declarations, Java 25](https://openjdk.org/jeps/511): standardization of module imports.
- [Java Language Specification SE 27 §7.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5): type, package, static, and module import forms and scope rules.
- [Java Language Specification SE 27 §7.5.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5.5): module imports, exports/readability, transitive imports, and name collisions.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `java.base`/`java.desktop`/`java.sql`/`java.se` examples and ambiguity resolution.
- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): confirms module imports became permanent in Java 25.
- [JLS SE 27 §7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.7): `requires`, `exports`, and readability rules.
- [Java 27 javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, targets, and compiler constraints.

**Expected outcome:** choose the right `import type/package/static/module` for each need; explain why module import does not open JPMS access or bring static methods directly into scope; resolve `List` collisions; identify JDK version requirements, recognizing that module imports **became standard in Java 25**; and build/test code against the appropriate runtime.
