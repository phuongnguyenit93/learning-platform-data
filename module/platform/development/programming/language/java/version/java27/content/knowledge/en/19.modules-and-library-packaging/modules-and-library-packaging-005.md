# Module import declarations and scope of imported names

A **module import declaration** lets a Java source file use public types exported by a module without listing every individual package. Since Java 25, the **`import module M;`** syntax has been an official language feature (JEP 511); in **Java 27**, it continues to be specified in the *Java Language Specification (JLS) §7.5.5*.

For example, a file using `List`, `Path`, `LocalDate`, and `Stream` from multiple packages of module `java.base` can start with a single line:

~~~java
import module java.base;
~~~

The crucial point is that **a module import only brings accessible type names into the scope of the compilation unit**. It does not open internal packages, add a `requires` edge to a named module's descriptor, import static methods, or make the same `import` apply to other Java files.

This lesson belongs to the **Modules and Library Packaging** chapter of the **Java 27 and related topics** module. The content uses only current Java rules and syntax, without relying on preview status from older Java releases.

## 1. Learning objectives

After this lesson, you will be able to:

- Write and read `import module M;` accurately in Java 27.
- Distinguish **single-module-import**, **single-type-import**, **type-import-on-demand**, and **static import**.
- Explain precisely which packages/types are imported when a module has `exports`, `exports ... to`, and `requires transitive`.
- Distinguish **importing type names**, **module readability**, and **type accessibility**.
- Determine the scope of imported names in ordinary, compact, and modular compilation units.
- Resolve simple-name collisions using explicit imports or fully qualified names.
- Understand shadowing rules among `import module`, `import java.util.*`, `import java.util.List`, and `java.lang`.
- Know when module imports make code clearer and when to keep granular imports to avoid ambiguity.

## 2. Distinguishing modules, packages, and types

### 2.1. Modules group packages

In the Java Platform Module System (JPMS):

- A **Module** has a name such as `java.base`, `java.sql`, `java.xml`, or `com.example.reports`.
- A **Package** groups types, such as `java.util`, `java.util.stream`, or `java.nio.file`.
- A **Type** is a class or interface (including records, enums, and annotation interfaces according to their respective declarations), such as `java.util.List` or `java.nio.file.Path`.
- The `module-info.java` descriptor declares module read relationships with `requires` and public APIs via `exports`.

Example:

~~~text
Module java.base
├── package java.lang
│   ├── String
│   └── Math
├── package java.util
│   ├── List
│   └── Map
├── package java.util.stream
│   └── Stream
├── package java.nio.file
│   └── Path
└── package java.time
    └── LocalDate
~~~

This is a simplified diagram, not a list of all packages and types in `java.base`.

### 2.2. Importing types is not the same as module `requires` in JPMS

The phrase "import module" sometimes causes the misconception that it replaces module dependency declarations. In fact, there are two separate layers of responsibility:

1. **JPMS** determines which modules are read and which packages are accessible.
2. An **import declaration** lets you write a simple name like `List` instead of `java.util.List` within the scope of a source file.

For a named module, `requires java.sql;` in `module-info.java` declares the dependency relationship. Meanwhile, `import module java.sql;` in a file using JDBC is syntax that brings those type names into scope in that file. The two statements serve different purposes and do not replace each other.

## 3. Overview of import kinds in Java

JLS §7.5 distinguishes five forms of imports:

| Form | Syntax | What does it bring into scope? |
|---|---|---|
| Single-type-import | `import java.util.List;` | One specific type |
| Type-import-on-demand | `import java.util.*;` | Accessible types of **one** package (or one type) on demand |
| Single-static-import | `import static java.lang.Math.PI;` | Specified static member(s) |
| Static-import-on-demand | `import static java.lang.Math.*;` | Accessible static members on demand |
| Single-module-import | `import module java.base;` | Public top-level types from packages exported by the module and modules readable through it |

The `*` in `import java.util.*;` **does not mean** importing all subpackages. For example, that statement does not import `java.util.stream.Stream`, because `java.util.stream` is a separate package.

By contrast, `import module java.base;` can make available simple names from **many different packages** exported by `java.base`.

### 3.1. Direct comparison example

Without module import:

~~~java
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;
import java.util.stream.Stream;

public class DetailedImports {
    static void show() {
        List<String> names = List.of("An", "Bình");
        Stream<String> stream = names.stream();

        System.out.println(stream.count());
        System.out.println(Path.of("notes.txt"));
        System.out.println(LocalDate.of(2026, 11, 27));
    }
}
~~~

With module import:

~~~java
import module java.base;

public class ModuleImports {
    static void show() {
        List<String> names = List.of("An", "Bình");
        Stream<String> stream = names.stream();

        System.out.println(stream.count());
        System.out.println(Path.of("notes.txt"));
        System.out.println(LocalDate.of(2026, 11, 27));
    }
}
~~~

Both examples use the exact same APIs; the second works not because Java automatically adds `requires` or reloads classes, but because simple names in the file are resolved through the module import.

## 4. Syntax and semantics of `import module M`

### 4.1. Official syntax

Per JLS §7.5.5, the syntax is:

~~~java
import module java.base;
import module java.sql;
~~~

General structure:

~~~text
import module ModuleName;
~~~

`ModuleName` is a **module name**, not a package name, not a class name, and not a JAR filename.

Invalid:

~~~java
// Wrong: import module must name a module, not a package.
// import module java.util;

// Wrong: this syntax has no wildcard.
// import module java.base.*;

// Wrong: module import is not a static import.
// import static module java.base;
~~~

In the example, `java.util` is a package inside module `java.base`. If you only want types from `java.util`, use `import java.util.*;` or specific single-type-imports.

### 4.2. Importing on demand

A module import does not force the program to actually use every type exported by the module. Type names are considered as needed when resolving names that appear in the file.

~~~java
import module java.base;

class Names {
    List<String> values = List.of("A", "B");
    Path file = Path.of("data.txt");
}
~~~

In this example, only `List` and `Path` are used. The compiler does not create variables or objects for all classes in `java.base`.

### 4.3. Imports only accessible public top-level types

A module import does not automatically import every element of a module:

- **Imports:** **public top-level classes and interfaces** in packages exported to the current module.
- **Does not import:** package-private top-level types from other packages.
- **Does not import:** types in internal packages not appropriately exported.
- **Does not directly import:** static methods/fields or member/nested types just because they are members of an imported class.
- **Does not import:** package names as standalone types.

Example:

~~~java
import module java.base;

class TypeAndMember {
    Map<String, Integer> map = Map.of("A", 1);

    // Entry is a nested interface of Map:
    Map.Entry<String, Integer> item = Map.entry("B", 2);

    // Cannot directly import the name 'Entry' solely via import module:
    // Entry<String, Integer> bad = Map.entry("C", 3);
}
~~~

To use the short name `Entry`, write `import java.util.Map.Entry;` if appropriate. Module import allows using `Map`, without turning every nested type into a standalone simple name.

Similarly:

~~~java
import module java.base;

class StaticMembers {
    double area(double r) {
        return Math.PI * r * r; // Math is visible via java.lang
    }

    // Cannot reference PI without qualifier unless using import static:
    // double invalid = PI;
}
~~~

To write `PI` directly, use `import static java.lang.Math.PI;`; module import does not replace static import.

## 5. Which packages does a module import bring in?

### 5.1. Two groups per JLS §7.5.5

Suppose a file contains:

~~~java
import module M;
~~~

This statement performs an on-demand import of public top-level types from:

1. **Packages exported by module `M` to the current module.**
2. **Packages exported by modules that the current module reads by virtue of reading `M`**, i.e., the corresponding `requires transitive` chain.

This lets code use `M`'s API and related types that `M` exposes via transitive dependencies.

**Not every module that `M` specifies in `requires` is pulled into the import.** Ordinary `requires` and `requires transitive` differ regarding readability for dependent modules.

### 5.2. Example on a hypothetical module graph

Suppose modules have descriptors:

~~~java
// module M0
module M0 {
    requires M1;
}
~~~

~~~java
// module M1
module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;

    requires transitive M4;
    requires M5;
}
~~~

~~~java
// module M4
module M4 {
    exports p10;
}
~~~

~~~java
// module M5
module M5 {
    exports p11;
}
~~~

In a file belonging to `M0`:

~~~java
package q;

import module M1;

class Example {
    // Can use simple names of public top-level types
    // in p1, p2, and p10 if they are not shadowed/ambiguous.
}
~~~

Analysis:

| Package | Brought into scope by module import? | Why? |
|---|---|---|
| `p1` | Yes | `M1` exports it publicly |
| `p2` | Yes | `M1` exports it qualified to `M0` |
| `p3` | No | Exported only to `M3`, not `M0` |
| `p10` | Yes | `M1 requires transitive M4`; `M4` exports `p10` |
| `p11` | No | `M1 requires M5` normally, creating no transitive readability for `M0` |

This example directly illustrates JLS §7.5.5 rules; modules `M0` through `M5` are illustrative symbols, not built-in Java SE modules.

### 5.3. Real example: `java.sql` brings in logging and XML

Per the current descriptor of `java.sql`, this module exports `java.sql` and `javax.sql`, while having `requires transitive` on modules such as `java.logging` and `java.xml`.

Therefore, when the current module reads `java.sql`, the statement:

~~~java
import module java.sql;
~~~

can make available simple names such as:

- `Connection` and `DriverManager` from `java.sql`.
- `Logger` from `java.util.logging`, belonging to `java.logging`.
- `DocumentBuilderFactory` from `javax.xml.parsers`, belonging to `java.xml`.

Example:

~~~java
import module java.sql;

class SqlTypes {
    Connection connection;
    Logger logger;
    DocumentBuilderFactory parserFactory;
}
~~~

The fields above only illustrate name resolution; they do not open a database connection or instantiate a parser. In a **named module**, readability must still be ensured (for instance, declaring `requires java.sql;`).

### 5.4. Module `java.se`: does not import everything in the JDK

`java.se` is an **aggregator module**, bundling many Java SE modules via transitive relationships; an aggregator module may export no packages of its own yet still allow `import module java.se;` to bring type names of related modules into scope.

That is **not** equivalent to "importing every class in the JDK", because the JDK contains additional modules/tools/APIs outside the set made readable by `java.se`. It also increases the risk of simple-name collisions, so it is usually unnecessary for a file using only a few packages.

Do not rely on changes that were still in preview status when explaining this stable feature. In production code, choosing smaller, explicit modules directly is usually easier to maintain.

## 6. Prerequisite: the module must be readable

### 6.1. Import does not create readability

Key rule in JLS §7.5.5:

**A compile-time error occurs if the module named in a single-module-import is not read by the current module.**

In a named module:

~~~java
// module-info.java
module com.example.reports {
    requires java.sql;
}
~~~

A source file belonging to `com.example.reports` can write:

~~~java
package com.example.reports;

import module java.sql;

public class Report {
    DriverManager managerReference; // Illustrating type name only
}
~~~

`DriverManager` is a class with static methods; there is no business reason to declare a field of that type in real code. You can write `DriverManager.class.getModule()` to illustrate the type name without creating an instance.

If you omit `requires java.sql;` and the current module does not read `java.sql` via any other relationship, `import module java.sql;` **cannot** substitute for `requires` and will result in a compile-time error.

### 6.2. `java.base` is a special case

Every module reads `java.base` under JPMS rules, and `java.lang` is automatically available via implicit import. Thus a source file in a named module can use:

~~~java
import module java.base;
~~~

without writing `requires java.base;` in the module descriptor.

This does not open access to internal APIs of `java.base` that are not exported; module readability and accessibility must still be satisfied.

### 6.3. Modules read via `requires transitive` can also be imported

Suppose `M0` has `requires M1;` and `M1` has `requires transitive M4;`. When the module graph is resolved, `M0` reads `M4` via the transitive relationship.

Therefore `M0` can write `import module M4;` if module `M4` is readable at compile time, even though `M0`'s `module-info.java` does not contain `requires M4;` directly. Validity depends on **actual readability**, not merely whether the module name appears in a direct `requires`.

### 6.4. Files outside a named module can still use it

A program on the classpath belonging to the unnamed module can use module imports for resolved and readable system modules:

~~~java
import module java.base;

public class SimpleApp {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3);
        System.out.println(numbers);
    }
}
~~~

This does not require the author to create `module-info.java`. However, for **custom modules not automatically resolved**, the module path and observability/readability must be properly configured. Do not assume that just because a JAR is on the classpath, `import module module.name;` will always compile.

## 7. Scope of imported names: which compilation units are affected?

### 7.1. Only within the compilation unit containing the import

Per JLS §7.5 and §6.3, imported names are in scope only within the **compilation unit** containing the import declaration.

~~~text
src/example/
├── First.java
└── Second.java
~~~

`First.java`:

~~~java
package example;

import module java.base;

public class First {
    List<String> names = List.of("A", "B");
}
~~~

`Second.java`:

~~~java
package example;

public class Second {
    // No import in this file:
    // List<String> names = List.of("A"); // cannot resolve List

    java.util.List<String> names = java.util.List.of("A");
}
~~~

Even though both files are in package `example`, `import module java.base;` in `First.java` does not affect `Second.java`.

Imports also **do not propagate to subpackages**, do not let other files compiled in the same batch see simple names automatically, and do not become an API that a JAR "exports" to consumers.

### 7.2. Scope includes type declarations and their contents

In an ordinary compilation unit, imported names can be used throughout the class/interface declarations in that file, including members and method bodies.

~~~java
package example;

import module java.base;

public class Library {
    private final List<String> titles = new ArrayList<>();

    public void add(String title) {
        titles.add(title);
    }

    public List<String> all() {
        return List.copyOf(titles);
    }
}

interface Timestamped {
    Instant createdAt();
}
~~~

`List`, `ArrayList`, and `Instant` all come from packages exported by `java.base`. The import statement at the top of the file applies to all type declarations in the same compilation unit, not only the first class.

### 7.3. Imports do not bring names into scope for other imports

Names brought into scope by an import declaration are **not in scope inside other import declarations in the same file**.

~~~java
import module java.base;
import static java.lang.Math.PI; // Use full name of Math

class Circle {
    double area(double r) {
        return PI * r * r;
    }
}
~~~

Do not assume that after `import module java.base;` you can write `import static Math.PI;`: names in import declarations must obey the grammar and naming rules directly, rather than using a simple name from a preceding import.

### 7.4. Module import in `module-info.java`

JLS §7.3 allows a **modular compilation unit** to have import declarations before the module declaration. For example:

~~~java
// module-info.java
import module java.sql;

module com.example.jdbcclient {
    requires java.sql;
    uses Driver; // java.sql.Driver
}
~~~

`Driver` is resolved via the module import **within `module-info.java` itself**. It does not turn `Driver` into a short name across all other classes in the module. Those classes still need their own imports or qualified names.

This is the difference between **import scope** and **module scope**: a module descriptor publishes dependencies and services, whereas imports only assist naming inside the descriptor file itself.

### 7.5. `package-info.java` and annotations

A `package-info.java` file can contain package declarations/annotations and import declarations:

~~~java
@Deprecated
package example.api;

import module java.base;
~~~

Using `@Deprecated` here only illustrates package annotation syntax; it is **not** a suggestion to mark an actual package as deprecated.

An import declaration can supply type names used in **annotations on the package declaration**, but does not give other classes in the package those simple names automatically. Imports in `package-info.java` are not a shared import block for the entire package.

### 7.6. Compact source files and implicit import of `java.base`

In Java 27, for a **compact compilation unit** (a compact source file under current syntax), JLS §7.3 treats all public top-level types in packages exported by `java.base` as if `import module java.base;` were implicitly present.

Example of a compact source file with an instance `main`:

~~~java
void main() {
    List<String> names = List.of("Java", "Modules");
    System.out.println(names);
}
~~~

Within a compact source file, `List` can be used without an explicit `import module java.base;` line.

**Do not generalize this rule to ordinary compilation units**: a regular Java class still has an implicit `java.lang.*`, not automatic access to `java.util.List`, `java.nio.file.Path`, etc., without appropriate imports.

## 8. Simple-name collisions when importing multiple modules

### 8.1. Two modules can export types with the same name

Classic example:

- `java.base` exports `java.util.List` (interface).
- `java.desktop` exports `java.awt.List` (class).

If both are imported:

~~~java
import module java.base;
import module java.desktop;

public class Ambiguous {
    // Error: List is ambiguous between java.util.List and java.awt.List.
    // List values;
}
~~~

Wherever the simple name `List` is used while two types are both candidates and neither is shadowed, the compiler cannot arbitrarily pick one. This is a **compile-time error when using an ambiguous name**, not something Java resolves by the order of the two import lines.

### 8.2. A single module can also contain colliding names

Module `java.desktop` exports multiple packages, including:

- `javax.swing.text.Element` (interface).
- `javax.swing.text.html.parser.Element` (class).

Thus:

~~~java
import module java.desktop;

class AmbiguousElement {
    // Element element; // name can be ambiguous
}
~~~

Do not assume that "importing only one module" guarantees every simple name is unique.

### 8.3. Resolving with single-type-import

~~~java
import module java.base;
import module java.desktop;

import java.util.List; // Explicitly choose java.util.List.

public class ExplicitList {
    List<String> names = List.of("An", "Bình");
}
~~~

Per JLS §6.4.1, an eligible **single-type-import** shadows types with the same simple name imported via single-module-import. This is a clear way to keep the convenience of module imports while selecting a specific type where conflicts occur.

### 8.4. Resolving with fully qualified names

~~~java
import module java.base;
import module java.desktop;

public class QualifiedNames {
    java.util.List<String> names = java.util.List.of("A");
    java.awt.List legacyGuiWidget; // Illustrating the other type name only.
}
~~~

A fully qualified name makes clear which type is intended. In this lesson, `java.awt.List` is used solely as a **name-collision** example, not as a recommendation to use AWT for new UI development.

Do not try to "fix" collisions by reordering import lines: Java does not pick the last imported type under a *last-wins* rule.

### 8.5. Duplicate module imports have no additive effect

~~~java
import module java.base;
import module java.base;
~~~

Two lines importing the same module behave identically to one line. The JLS specifies that duplicate module imports (beyond one) are redundant and not an error solely for repeating the module name.

In code reviews, removing duplicate lines is still good practice to reduce noise for readers.

## 9. Shadowing: precedence rules when multiple name sources exist

### 9.1. Do not use import line order to explain resolution

A simple name can originate from a declaration in the file, the same package, an implicit import, a package-on-demand import, a module import, or a single-type-import.

The **shadowing and obscuring** rules of JLS §6.4 determine which candidate remains visible. There is no "first module import wins" or "last module import wins" rule.

### 9.2. Single-type-import takes precedence over module import

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

class Sample {
    List<String> items = List.of("X");
}
~~~

`List` in `Sample` is `java.util.List` thanks to the explicit import.

### 9.3. Type-import-on-demand can shadow module import

JLS §6.4.1 specifies that a type-import-on-demand can shadow a single-module-import when both introduce the same simple name:

~~~java
import module java.base;
import module java.desktop;
import java.util.*;

class PackageDemandWins {
    List<String> values = List.of("A", "B");
}
~~~

Here `java.util.*` brings `java.util.List` into scope and shadows the `List` candidate from the module imports. However, using single-type-import `import java.util.List;` usually expresses intent more clearly.

This is a notable distinction: two on-demand imports at the **package** level and **module** level are not always treated identically to two ordinary package-on-demand imports.

### 9.4. `java.lang` implicit import takes precedence over module import

Every compilation unit is treated as having an implicit `import java.lang.*;`. Under JLS §6.4.1, types from the implicit `java.lang.*` can shadow same-named types imported via single-module-import.

~~~java
import module java.base;

class Hello {
    String message = "Hello";
}
~~~

`String` is already available even without the module import, because it belongs to `java.lang`.

Do not conclude that `import module M;` replaces all existing simple-name resolution in a file: shadowing rules from other declarations still apply.

### 9.5. Type declarations in the same file or closer scope

Top-level/nested/local declarations also participate in shadowing and obscuring rules. For example:

~~~java
import module java.base;

class Container {
    static final class List {
        // Container's own type.
    }

    List value; // Container.List, not java.util.List.
}
~~~

A nested type `List` inside `Container` can shadow the `List` type of the same simple name brought in via module import wherever it is in scope.

To use the collection type:

~~~java
class Container2 {
    static final class List {
    }

    java.util.List<String> names = java.util.List.of("A");
}
~~~

A fully qualified name avoids confusion when an enclosing scope already declares a colliding name.

### 9.6. Quick-reference table for name collisions

| Situation | Practical rule |
|---|---|
| Two module imports introduce two different `List` types | Can be ambiguous where the simple name is used |
| Add `import java.util.List;` | Single-type-import resolves the name `List` |
| Add `import java.util.*;` | Per JLS, package-on-demand import can shadow module import |
| `java.lang.String` and a same-named type from module import | Implicit `java.lang.*` takes precedence by shadowing |
| Nested/local type declared with same name | Scope and shadowing of the closer declaration apply |
| Write `java.util.List` | Bypasses simple-name ambiguity for `List` |
| Swap the order of two `import module` lines | Does not resolve ambiguity |
| Import the same module twice | Produces no new effect |

## 10. Practical example: a standalone Java file

Save as `ModuleImportDemo.java` and compile with JDK 27.

~~~java
import module java.base;

public class ModuleImportDemo {

    public static void main(String[] args) {
        List<String> technologies = List.of("Java", "JPMS", "JLS");

        List<String> upper = technologies.stream()
                .map(String::toUpperCase)
                .toList();

        Path file = Path.of("docs", "guide.txt");
        LocalDate releaseDay = LocalDate.of(2026, 11, 27);

        System.out.println(upper);
        System.out.println(file);
        System.out.println(releaseDay);
    }
}
~~~

Compile and run:

~~~bash
javac ModuleImportDemo.java
java ModuleImportDemo
~~~

In this file:

- `List` is `java.util.List`.
- `Path` is `java.nio.file.Path`.
- `LocalDate` is `java.time.LocalDate`.
- `String` and `System` are already implicitly imported via `java.lang`.
- `import module java.base;` allows public simple names from different packages of `java.base` to appear in the file.

A module import does not cause runtime execution to return anything different from equivalent single-type-imports. It is a feature that improves **source-code authoring and compile-time name resolution**.

## 11. Practical example: named module and module path

### 11.1. Illustrative structure

~~~text
src/
└── com.example.reports/
    ├── module-info.java
    └── com/
        └── example/
            └── reports/
                └── ReportApp.java
~~~

File `module-info.java`:

~~~java
module com.example.reports {
    requires java.sql;

    exports com.example.reports;
}
~~~

File `ReportApp.java`:

~~~java
package com.example.reports;

import module java.sql;

public final class ReportApp {

    public static void main(String[] args) {
        // DriverManager is exported directly by java.sql.
        System.out.println(DriverManager.class.getModule().getName());

        // java.sql requires transitive java.logging.
        System.out.println(Logger.class.getModule().getName());

        // java.sql also requires transitive java.xml.
        System.out.println(
                DocumentBuilderFactory.class.getModule().getName());
    }
}
~~~

The example needs no database connection. It simply demonstrates three type names resolved by the compiler from the module import and `java.sql`'s transitive dependencies.

### 11.2. Compile and run

From the parent directory of `src`:

~~~bash
javac -d mods --module-source-path src --module com.example.reports
java --module-path mods --module com.example.reports/com.example.reports.ReportApp
~~~

The expected output is the names of the modules containing the three types:

~~~text
java.sql
java.logging
java.xml
~~~

Key distinction: the program runs because `com.example.reports` **reads** `java.sql` via `requires`, and `java.sql` exposes transitive readability to the related modules. The import only reduces the need to write fully qualified type names.

### 11.3. What if `requires java.sql` is removed?

If the descriptor is changed to:

~~~java
module com.example.reports {
    exports com.example.reports;
}
~~~

while no other relationship makes `java.sql` readable, `import module java.sql;` becomes invalid. There is no way to "just import in the Java file" to avoid declaring a dependency when a named module must read that module.

### 11.4. Importing in `module-info.java` is a separate scope

You can write a modular compilation unit:

~~~java
import module java.sql;

module com.example.jdbcclient {
    requires java.sql;
    uses Driver; // Short name for java.sql.Driver.
}
~~~

This is an **independent example**, not a third file to add into `com.example.reports` above. If `Driver` is needed as a simple name in `ReportApp.java`, that file must still have its own import or use `java.sql.Driver`.

## 12. Module import vs. specific imports: how to choose?

### 12.1. When module import makes sense

Use `import module M;` when:

- A file genuinely uses many APIs across multiple packages of the same module.
- The module exports a cohesive API and grouping imports by module clarifies intent.
- Short code or learning examples frequently use many Java SE classes.
- Type names rarely collide and the team agrees on conventions for handling ambiguity.

For example, an application working with `Path`, `Files`, `List`, `Stream`, and `LocalDate`—all in `java.base`—can replace many import lines with one `import module java.base;`.

### 12.2. When single-type-import is easier to maintain

Use specific imports when:

- The file only needs one or two types from a module.
- Two imported modules share many colliding simple names.
- Code reviews benefit from immediately seeing the file's key type dependencies.
- You want to avoid future exported types added to a module turning an existing simple name ambiguous.
- Team conventions specify granular import or formatting rules.

Example:

~~~java
import java.util.List;
import java.nio.file.Path;
~~~

If only these two types are needed, two single-type-imports can be clearer than importing all of `java.base`.

There is no mandatory rule that module imports are "more modern" in every situation. It is an official syntactic option, while API quality and maintainability depend on context.

### 12.3. Mixing flexibly

~~~java
import module java.base;
import java.util.List;

class HybridImports {
    List<String> values = List.of("A", "B");
    Path file = Path.of("data.txt");
}
~~~

Explicitly importing `List` can be useful if the author wants to express an explicit choice where collision risk exists, while using other types through the module import.

### 12.4. Do not import to bypass encapsulation

Module imports are not an authorization mechanism. They do not:

- Automatically add `requires M;` in `module-info.java`.
- Automatically turn unexported packages into public API.
- Replace `opens` or enable deep reflection into closed packages.
- Automatically cause a custom module on the module path to be resolved/read if configuration does not permit it.
- Automatically create runtime dependencies to invoke service providers.
- Automatically import static members or nested types as standalone simple names.

Those capabilities are governed by other Java and JPMS rules.

## 13. Common errors and fixes

| Misconception or error | Correct understanding and fix |
|---|---|
| Writing `import module java.util;` | `java.util` is a package; use `java.base` or `import java.util.*;` |
| Writing `import module java.base.*;` | Module imports have no `*` wildcard |
| Thinking module import replaces `requires` | Named modules must still read modules per JPMS |
| Thinking import makes internal packages public | Only genuinely accessible types can be used |
| Thinking import has package/module-wide scope | Scope is limited to the compilation unit containing the import |
| Expecting `import module java.base;` to import static `PI` | Use `Math.PI` or a corresponding static import |
| Expecting `Entry` to be in scope because `Map` is imported | Nested types do not automatically get simple names; use `Map.Entry` or a separate import |
| Thinking `import java.util.*;` imports `Stream` | `java.util.stream` is a different package |
| Thinking all `requires` of `M` are imported transitively | Only modules read via appropriate readability edges are included |
| Thinking `import module java.se;` means all JDK types | Only the associated exported/readable module and package set is included |
| Swapping order of two module imports to pick `List` | No precedence by line order; use single-type-import or FQN |
| Assuming only multiple module imports can be ambiguous | A single module can also export multiple packages with colliding simple names |
| Thinking `package-info` imports apply to every file in the package | Applies only to the `package-info.java` compilation unit |
| Thinking `module-info` imports apply to every class in the module | Imports in `module-info.java` assist names only in that descriptor |
| Thinking ordinary classes automatically get all `java.base` APIs like compact source files | Ordinary units only have implicit `java.lang.*`, whereas compact units have their own implicit rule |
| Repeating `import module M;` to boost effectiveness | Duplicate module imports are redundant |

## 14. Checklist when reading or reviewing a file with module imports

When encountering `import module M;`, ask in order:

1. Is `M` a **module name** or just a package name?
2. Is the file in a **named module**, **unnamed module**, or **compact source file**?
3. Does the current module **read `M`** in the resolved graph?
4. Which packages does `M` export to the current module?
5. Does `M` have any `requires transitive` dependencies that bring additional exported packages into scope?
6. Is the type name used actually **public top-level** and **accessible**?
7. Does the file have any single-type-imports, package-on-demand imports, nested types, or closer-scope names that could shadow it?
8. Could the simple name come from multiple packages and cause ambiguity?
9. Does a name like `Map.Entry` need to be accessed via its outer type rather than the simple name `Entry`?
10. Do other files in the same package have their own imports?
11. Does `module-info.java` declare appropriate dependencies, or is an import being treated as if it were `requires`?
12. Does using module import truly improve readability over specific imports in this file?

## 15. Self-check exercises

1. Why does `import module java.base;` allow using both `List` and `Path`, while `import java.util.*;` does not allow using `Path`?
2. Does `import module M;` execute class initialization or instantiate any objects?
3. Given module `M1` with `requires M5;` but not `requires transitive M5;`, does importing `M1` automatically bring in names from `M5`?
4. Why can `exports p2 to M0;` let `M0` see types in `p2` while preventing other modules from seeing them?
5. What happens if `M0` does not read `M1` yet source code writes `import module M1;`?
6. Does the effect of a module import in `First.java` extend to `Second.java` in the same package?
7. Why can `List` be ambiguous when importing both `java.base` and `java.desktop`?
8. Can a single module cause simple-name ambiguity? Give an example.
9. How does `import java.util.List;` change how the name `List` is resolved when the file already imports both modules above?
10. Do `import java.util.*;` and `import module java.base;` have the same shadowing precedence?
11. Why is `String` available in an ordinary Java file even without `import module java.base;`?
12. Can `import module java.sql;` make `Logger` and `DocumentBuilderFactory` available, and why?
13. Does an import in `module-info.java` make `Driver` automatically visible in `ReportApp.java`?
14. How does a Java 27 compact source file's implicit import rule differ from an ordinary compilation unit?
15. How does choosing single-type-imports vs. module imports affect name-collision risk and maintainability?

## 16. Official references

- [JLS Java SE 27 — §7.5 Import Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.5): the five import forms, scope, and usage conditions.
- [JLS Java SE 27 — §7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.5.5): syntax of `import module M;`, exported packages, readability, transitive dependencies, and name ambiguity.
- [JLS Java SE 27 — §7.3 Compilation Units](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.3): ordinary, compact, and modular compilation units; implicit imports.
- [JLS Java SE 27 — §6.3 Scope of a Declaration](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.3): scope of imported names within a compilation unit.
- [JLS Java SE 27 — §6.4.1 Shadowing](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.4.1): precedence rules for single-type, package-on-demand, and module imports.
- [JLS Java SE 27 — §7.7 Module Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7): structure of `module-info.java`, `requires`, and `exports`.
- [Java SE 27 API — module java.sql](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/module-summary.html): public exports and indirect exports via `java.logging`, `java.xml`.
- [Java SE 27 API — module java.se](https://docs.oracle.com/en/java/javase/27/docs/api/java.se/module-summary.html): aggregator module role and indirectly exported packages.
- [Oracle Java 25 Language Guide — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): description of the feature when finalized (still applicable to Java 27).
